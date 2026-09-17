"""Exits from the terminal `failed` status: back to draft (retry state wiped)
or into `archived` (hidden, kept). Plus the queue stats that make a single
broken account visible, and the guarantee that the scheduler never sees an
archived post.

Same MockTransport harness as test_posts_management.py.
"""

import json
from urllib.parse import parse_qs

import httpx
import pytest

_REAL_ASYNC_CLIENT = httpx.AsyncClient

FUTURE = "2099-01-01T00:00:00+00:00"
PAST = "2000-01-01T00:00:00+00:00"
ACCOUNT = "7914d6a5-a80a-420c-8284-6ffc455c05b7"


@pytest.fixture(autouse=True)
def _fake_user(monkeypatch):
    async def _uid(authorization=None):
        return "test-user"

    monkeypatch.setattr("routers.posts._get_user_id", _uid)


def _factory(handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    return factory


def _patch_posts(monkeypatch, handler):
    monkeypatch.setattr("routers.api_keys.SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setattr("routers.posts.httpx.AsyncClient", _factory(handler))


def _row(status="failed", **extra):
    base = {
        "id": "p1",
        "content": "hello",
        "platform": "vk",
        "status": status,
        "scheduled_at": PAST,
        "user_id": "test-user",
        "account_id": ACCOUNT,
        "retry_count": 3,
        "next_retry_at": None,
        "last_error": "VK API error at wall.post 214: access to the wall is closed",
    }
    base.update(extra)
    return base


def _query(request):
    return {k: v[0] for k, v in parse_qs(request.url.query.decode()).items()}


# --------------------------------------------------------------------------- #
# POST /{id}/draft — failed is no longer a dead end
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("status", ["failed", "archived"])
def test_draft_from_failed_or_archived_wipes_retry_state(client, monkeypatch, status):
    captured = {}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status=status)])
        captured["body"] = json.loads(request.content)
        captured["query"] = _query(request)
        return httpx.Response(200, json=[_row(status="draft", scheduled_at=None, retry_count=0, last_error=None)])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/p1/draft")
    assert resp.status_code == 200
    assert resp.json()["status"] == "draft"
    assert captured["body"] == {
        "status": "draft",
        "scheduled_at": None,
        "retry_count": 0,
        "next_retry_at": None,
        "last_error": None,
    }
    # The conditional write must admit the source status, or the guard read
    # would pass and the PATCH match zero rows.
    assert status in captured["query"]["status"]


@pytest.mark.parametrize("status", ["published", "publishing", "retrying"])
def test_draft_409_for_live_statuses(client, monkeypatch, status):
    def handler(request):
        return httpx.Response(200, json=[_row(status=status)])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/p1/draft")
    assert resp.status_code == 409


# --------------------------------------------------------------------------- #
# POST /{id}/archive
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("status", ["failed", "draft"])
def test_archive_changes_only_status(client, monkeypatch, status):
    captured = {}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status=status)])
        captured["body"] = json.loads(request.content)
        captured["query"] = _query(request)
        return httpx.Response(200, json=[_row(status="archived")])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/p1/archive")
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"
    # Only the status flips — retry_count/last_error stay as history.
    assert captured["body"] == {"status": "archived"}
    assert captured["query"]["status"] == "in.(draft,failed)"


@pytest.mark.parametrize("status", ["scheduled", "published", "publishing", "retrying", "archived"])
def test_archive_409_for_other_statuses(client, monkeypatch, status):
    seen = {"patched": False}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status=status)])
        seen["patched"] = True
        return httpx.Response(200, json=[_row(status="archived")])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/p1/archive")
    assert resp.status_code == 409
    assert seen["patched"] is False


def test_archive_409_on_race(client, monkeypatch):
    """Guard read says draft, the conditional PATCH matches nothing
    (scheduler claimed it in between) -> 409, not a silent 200."""
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="draft")])
        return httpx.Response(200, json=[])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/p1/archive")
    assert resp.status_code == 409


def test_archived_cannot_be_deleted_edited_or_published(client, monkeypatch):
    def handler(request):
        return httpx.Response(200, json=[_row(status="archived")])

    _patch_posts(monkeypatch, handler)
    assert client.request("DELETE", "/api/posts/p1").status_code == 409
    assert client.patch("/api/posts/p1", json={"content": "x"}).status_code == 409
    resp = client.post("/api/posts/p1/publish")
    assert resp.status_code == 409
    assert "draft" in resp.json()["detail"]


# --------------------------------------------------------------------------- #
# PATCH /{id} — no back door into archived (or any non-editable status)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("status", ["archived", "published", "failed", "publishing"])
def test_patch_cannot_set_foreign_status(client, monkeypatch, status):
    seen = {"patched": False}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="scheduled", scheduled_at=FUTURE)])
        seen["patched"] = True
        return httpx.Response(200, json=[_row(status=status)])

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"status": status})
    assert resp.status_code == 400
    assert "/archive" in resp.json()["detail"]
    assert seen["patched"] is False


def test_patch_still_moves_draft_to_scheduled(client, monkeypatch):
    captured = {}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="draft", scheduled_at=None)])
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=[_row(status="scheduled", scheduled_at=FUTURE)])

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"status": "scheduled", "scheduled_at": FUTURE})
    assert resp.status_code == 200
    assert captured["body"]["status"] == "scheduled"


# --------------------------------------------------------------------------- #
# GET / — archived hidden unless asked for
# --------------------------------------------------------------------------- #

def test_list_hides_archived_by_default(client, monkeypatch):
    captured = {}

    def handler(request):
        captured["query"] = _query(request)
        return httpx.Response(200, json=[])

    _patch_posts(monkeypatch, handler)
    assert client.get("/api/posts/").status_code == 200
    assert captured["query"]["status"] == "neq.archived"


def test_list_returns_archived_when_asked(client, monkeypatch):
    captured = {}

    def handler(request):
        captured["query"] = _query(request)
        return httpx.Response(200, json=[_row(status="archived")])

    _patch_posts(monkeypatch, handler)
    resp = client.get("/api/posts/?status=archived")
    assert resp.status_code == 200
    assert captured["query"]["status"] == "eq.archived"
    assert resp.json()[0]["status"] == "archived"


# --------------------------------------------------------------------------- #
# POST /bulk-archive — one account, one status, one cut-off, ids returned
# --------------------------------------------------------------------------- #

def test_bulk_archive_returns_touched_ids(client, monkeypatch):
    captured = {}

    def handler(request):
        if "publisher_accounts" in request.url.path:
            return httpx.Response(200, json=[{"id": ACCOUNT}])
        captured["method"] = request.method
        captured["body"] = json.loads(request.content)
        captured["query"] = _query(request)
        return httpx.Response(200, json=[{"id": "a"}, {"id": "b"}, {"id": "c"}])

    _patch_posts(monkeypatch, handler)
    resp = client.post(
        "/api/posts/bulk-archive",
        json={"account_id": ACCOUNT, "before": "2026-08-13T00:00:00Z"},
    )
    assert resp.status_code == 200
    assert resp.json() == {"archived": ["a", "b", "c"], "count": 3}
    assert captured["method"] == "PATCH"
    assert captured["body"] == {"status": "archived"}
    q = captured["query"]
    assert q["account_id"] == f"eq.{ACCOUNT}"
    assert q["user_id"] == "eq.test-user"
    assert q["status"] == "eq.failed"
    assert q["scheduled_at"] == "lt.2026-08-13T00:00:00+00:00"
    assert "created_at" not in q


def test_bulk_archive_drafts_cut_off_by_created_at(client, monkeypatch):
    """Drafts usually have scheduled_at=NULL (revert-to-draft nulls it) and
    `lt` never matches NULL — so the draft sweep must key on created_at."""
    captured = {}

    def handler(request):
        if "publisher_accounts" in request.url.path:
            return httpx.Response(200, json=[{"id": ACCOUNT}])
        captured["query"] = _query(request)
        return httpx.Response(200, json=[{"id": "d1"}])

    _patch_posts(monkeypatch, handler)
    resp = client.post(
        "/api/posts/bulk-archive",
        json={"account_id": ACCOUNT, "before": "2026-08-13", "status": "draft"},
    )
    assert resp.status_code == 200
    assert resp.json()["archived"] == ["d1"]
    q = captured["query"]
    assert q["status"] == "eq.draft"
    assert q["created_at"] == "lt.2026-08-13T00:00:00+00:00"
    assert "scheduled_at" not in q


def test_bulk_archive_rejects_non_archivable_status(client, monkeypatch):
    seen = {"patched": False}

    def handler(request):
        seen["patched"] = True
        return httpx.Response(200, json=[])

    _patch_posts(monkeypatch, handler)
    resp = client.post(
        "/api/posts/bulk-archive",
        json={"account_id": ACCOUNT, "before": FUTURE, "status": "published"},
    )
    assert resp.status_code == 400
    assert seen["patched"] is False


def test_bulk_archive_403_for_foreign_account(client, monkeypatch):
    seen = {"patched": False}

    def handler(request):
        if "publisher_accounts" in request.url.path:
            return httpx.Response(200, json=[])
        seen["patched"] = True
        return httpx.Response(200, json=[])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/bulk-archive", json={"account_id": ACCOUNT, "before": FUTURE})
    assert resp.status_code == 403
    assert seen["patched"] is False


def test_bulk_archive_400_on_bad_date(client, monkeypatch):
    _patch_posts(monkeypatch, lambda request: httpx.Response(200, json=[{"id": ACCOUNT}]))
    resp = client.post("/api/posts/bulk-archive", json={"account_id": ACCOUNT, "before": "yesterday"})
    assert resp.status_code == 400


# --------------------------------------------------------------------------- #
# GET /stats — failed broken down per account, archived kept apart
# --------------------------------------------------------------------------- #

def test_stats_breaks_failed_down_by_account(client, monkeypatch):
    rows = (
        [{"status": "failed", "account_id": ACCOUNT}] * 21
        + [{"status": "failed", "account_id": "other"}] * 2
        + [{"status": "archived", "account_id": ACCOUNT}] * 5
        + [{"status": "published", "account_id": ACCOUNT}] * 3
        + [{"status": "draft", "account_id": None}]
    )
    captured = {}

    def handler(request):
        captured["query"] = _query(request)
        captured["range"] = request.headers.get("Range")
        return httpx.Response(200, json=rows)

    _patch_posts(monkeypatch, handler)
    resp = client.get("/api/posts/stats")
    assert resp.status_code == 200
    body = resp.json()
    assert captured["query"]["user_id"] == "eq.test-user"
    assert captured["range"] == "0-999"
    assert body["total"] == 32
    assert body["active"] == 27
    assert body["counts"] == {"failed": 23, "archived": 5, "published": 3, "draft": 1}
    assert body["failed_by_account"] == {ACCOUNT: 21, "other": 2}


def test_stats_pages_past_postgrest_row_cap(client, monkeypatch):
    """Supabase caps a response at 1000 rows; a single fetch would silently
    under-count. The handler must keep paging until a short page."""
    ranges = []

    def handler(request):
        rng = request.headers["Range"]
        ranges.append(rng)
        start = int(rng.split("-")[0])
        if start == 0:
            return httpx.Response(200, json=[{"status": "published", "account_id": ACCOUNT}] * 1000)
        if start == 1000:
            return httpx.Response(200, json=[{"status": "failed", "account_id": ACCOUNT}] * 7)
        raise AssertionError(f"unexpected range {rng}")

    _patch_posts(monkeypatch, handler)
    body = client.get("/api/posts/stats").json()
    assert ranges == ["0-999", "1000-1999"]
    assert body["total"] == 1007
    assert body["counts"] == {"published": 1000, "failed": 7}
    assert body["failed_by_account"] == {ACCOUNT: 7}


def test_stats_route_is_not_shadowed_by_post_id(client, monkeypatch):
    """/stats must be declared before /{post_id}, otherwise it 404s as a
    post lookup for id='stats'."""
    def handler(request):
        assert "id" not in _query(request)
        return httpx.Response(200, json=[])

    _patch_posts(monkeypatch, handler)
    resp = client.get("/api/posts/stats")
    assert resp.status_code == 200
    assert resp.json()["counts"] == {}


# --------------------------------------------------------------------------- #
# Scheduler never touches archived posts
# --------------------------------------------------------------------------- #

@pytest.mark.asyncio
async def test_scheduler_poll_and_claim_exclude_archived(monkeypatch):
    from services import scheduler

    captured = {"poll": None, "claim": None}

    def handler(request):
        q = _query(request)
        if request.method == "GET":
            captured["poll"] = q
            # An archived post with a long-past scheduled_at is sitting in
            # the table; PostgREST would only return it if the filter let it.
            return httpx.Response(200, json=[])
        captured["claim"] = q
        return httpx.Response(200, json=[])

    monkeypatch.setattr(scheduler, "SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setattr(scheduler, "SUPABASE_URL", "https://dummy.supabase.co")
    monkeypatch.setattr(scheduler.httpx, "AsyncClient", _factory(handler))

    await scheduler.check_and_publish_scheduled_posts()
    assert "archived" not in captured["poll"]["or"]
    assert captured["poll"]["or"].startswith("(status.eq.scheduled,")

    # A direct "publish now" on an archived row must not win the claim either.
    assert await scheduler._claim_post("p1") is False
    assert "archived" not in captured["claim"]["status"]
