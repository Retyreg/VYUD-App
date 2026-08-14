"""Reels router: auth, upload validation, status guards, to-post loop.

Same approach as test_posts_management.py: handlers build raw
httpx.AsyncClient()s, so we swap in MockTransport; identity comes from
routers.api_keys._get_user_id, stubbed to 'test-user'.
"""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from main import app

_REAL_ASYNC_CLIENT = httpx.AsyncClient

client = TestClient(app, raise_server_exceptions=False)
AUTH = {"Authorization": "Bearer test-token"}

# reel_jobs.id — колонка uuid, и роутер отвергает не-uuid ещё до похода в
# PostgREST (иначе тот отвечает 400, а хендлер отдавал 500). Фикстуры должны
# быть настоящими uuid, как str(uuid4()) в create_upload.
JOB_ID = "11111111-1111-4111-8111-111111111111"


@pytest.fixture(autouse=True)
def _fake_user(monkeypatch):
    async def _uid(authorization=None):
        if not authorization:
            from fastapi import HTTPException

            raise HTTPException(status_code=401, detail="Missing Authorization header")
        return "test-user"

    monkeypatch.setattr("routers.api_keys._get_user_id", _uid)
    monkeypatch.setattr("routers.reels._get_user_id", _uid)
    monkeypatch.setattr("routers.reels.SUPABASE_URL", "https://dummy.supabase.co")
    monkeypatch.setattr("routers.reels.SUPABASE_KEY", "dummy")


def _job(status="range", **extra):
    base = {
        "id": "11111111-1111-4111-8111-111111111111",
        "user_id": "test-user",
        "source_type": "long_video",
        "source_url": "reels/test-user/11111111-1111-4111-8111-111111111111/source.mp4",
        "status": status,
        "output_url": None,
        "hook_text": "хук",
        "retry_count": 0,
    }
    base.update(extra)
    return base


def _patch_rest(monkeypatch, handler):
    monkeypatch.setattr("routers.reels.httpx.AsyncClient", _factory(handler))


def _factory(handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    return factory


# --- upload ---------------------------------------------------------------

def test_upload_requires_auth():
    resp = client.post(
        "/api/reels/upload",
        json={"filename": "a.mp4", "content_type": "video/mp4",
              "size_bytes": 100, "source_type": "long_video"},
    )
    assert resp.status_code == 401


def test_upload_rejects_non_video():
    resp = client.post(
        "/api/reels/upload",
        headers=AUTH,
        json={"filename": "a.gif", "content_type": "image/gif",
              "size_bytes": 100, "source_type": "long_video"},
    )
    assert resp.status_code == 400


def test_upload_rejects_oversize():
    resp = client.post(
        "/api/reels/upload",
        headers=AUTH,
        json={"filename": "a.mp4", "content_type": "video/mp4",
              "size_bytes": 600 * 1024 * 1024, "source_type": "long_video"},
    )
    assert resp.status_code == 400


def test_upload_creates_job_and_signs_url(monkeypatch):
    inserted = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/rest/v1/reel_jobs"):
            inserted.update(json.loads(request.content))
            return httpx.Response(201, json=[inserted])
        raise AssertionError(f"unexpected call {request.url}")

    _patch_rest(monkeypatch, handler)

    async def _sign(key):
        return {"upload_url": f"https://dummy.supabase.co/storage/v1/object/upload/sign/post-media/{key}?token=t",
                "key": key}

    monkeypatch.setattr("routers.reels.storage.create_signed_upload_url", _sign)

    resp = client.post(
        "/api/reels/upload",
        headers=AUTH,
        json={"filename": "demo.mov", "content_type": "video/quicktime",
              "size_bytes": 1024, "source_type": "screen_recording"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["job_id"] == inserted["id"]
    assert inserted["status"] == "created"
    assert inserted["source_url"].startswith("reels/test-user/")
    assert inserted["source_url"].endswith("source.mov")
    assert "upload_url" in body


# --- configure / render guards ---------------------------------------------

def _rest_with_job(monkeypatch, job):
    """GET returns the job; PATCH echoes merged fields honoring status filter."""
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json=[job])
        if request.method == "PATCH":
            statuses = None
            for k, v in request.url.params.items():
                if k == "status" and v.startswith("in.("):
                    statuses = v[4:-1].split(",")
            if statuses is not None and job["status"] not in statuses:
                return httpx.Response(200, json=[])
            merged = {**job, **json.loads(request.content)}
            return httpx.Response(200, json=[merged])
        raise AssertionError(f"unexpected {request.method} {request.url}")

    _patch_rest(monkeypatch, handler)


def test_configure_queues_render(monkeypatch):
    _rest_with_job(monkeypatch, _job(status="range"))
    resp = client.post(
        "/api/reels/11111111-1111-4111-8111-111111111111/configure",
        headers=AUTH,
        json={"trim_start_sec": 10, "trim_end_sec": 40, "hook_text": "Wow", "layout": "crop"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "render_queued"


def test_configure_rejected_while_rendering(monkeypatch):
    _rest_with_job(monkeypatch, _job(status="rendering"))
    resp = client.post("/api/reels/11111111-1111-4111-8111-111111111111/configure", headers=AUTH, json={"hook_text": "X"})
    assert resp.status_code == 409


def test_configure_validates_trim_order(monkeypatch):
    _rest_with_job(monkeypatch, _job(status="range"))
    resp = client.post(
        "/api/reels/11111111-1111-4111-8111-111111111111/configure",
        headers=AUTH,
        json={"trim_start_sec": 40, "trim_end_sec": 10},
    )
    assert resp.status_code == 400


def test_render_from_failed_requeues(monkeypatch):
    _rest_with_job(monkeypatch, _job(status="failed"))
    resp = client.post("/api/reels/11111111-1111-4111-8111-111111111111/render", headers=AUTH)
    assert resp.status_code == 200
    assert resp.json()["status"] == "render_queued"


def test_configure_rejects_foreign_music_key(monkeypatch):
    _rest_with_job(monkeypatch, _job(status="range"))
    for bad in ("reels/other-user/j2/music.mp3", "reels/test-user/../other-user/x.mp3"):
        resp = client.post(
            "/api/reels/11111111-1111-4111-8111-111111111111/configure",
            headers=AUTH,
            json={"music_url": bad},
        )
        assert resp.status_code == 400, bad


def test_configure_accepts_own_music_key(monkeypatch):
    _rest_with_job(monkeypatch, _job(status="range"))
    resp = client.post(
        "/api/reels/11111111-1111-4111-8111-111111111111/configure",
        headers=AUTH,
        json={"music_url": "reels/test-user/11111111-1111-4111-8111-111111111111/music.mp3"},
    )
    assert resp.status_code == 200


# --- ingest ------------------------------------------------------------------

def test_ingest_rejects_oversized_real_object(monkeypatch):
    _rest_with_job(monkeypatch, _job(status="created"))

    async def _info(key):
        return {"exists": True, "size": 600 * 1024 * 1024}

    monkeypatch.setattr("routers.reels.storage.object_info", _info)
    resp = client.post("/api/reels/11111111-1111-4111-8111-111111111111/ingest", headers=AUTH)
    assert resp.status_code == 400
    assert "too large" in resp.json()["detail"].lower()


def test_ingest_accepts_valid_object(monkeypatch):
    _rest_with_job(monkeypatch, _job(status="created"))

    async def _info(key):
        return {"exists": True, "size": 1024}

    monkeypatch.setattr("routers.reels.storage.object_info", _info)
    resp = client.post("/api/reels/11111111-1111-4111-8111-111111111111/ingest", headers=AUTH)
    assert resp.status_code == 200
    assert resp.json()["status"] == "uploaded"


# --- to-post ----------------------------------------------------------------

def test_to_post_requires_done(monkeypatch):
    _rest_with_job(monkeypatch, _job(status="range"))
    resp = client.post("/api/reels/11111111-1111-4111-8111-111111111111/to-post", headers=AUTH, json={})
    assert resp.status_code == 409


def test_to_post_requires_account(monkeypatch):
    """An account-less post would fall back to the (empty) env bot/channel at
    publish time and die with a cryptic Telegram 400 — reject it upfront."""
    _rest_with_job(monkeypatch, _job(status="done", output_url="https://cdn/reels/output.mp4"))
    resp = client.post("/api/reels/11111111-1111-4111-8111-111111111111/to-post", headers=AUTH, json={})
    assert resp.status_code == 400
    assert "account" in resp.json()["detail"].lower()


def test_to_post_rejects_foreign_account(monkeypatch):
    """A reel must never be attachable to another user's account (same guard
    as posts.py::create_post)."""
    job = _job(status="done", output_url="https://cdn/reels/output.mp4")
    _rest_with_job(monkeypatch, job)

    async def _deny(account_id, user_id):
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="Account not found or not yours")

    monkeypatch.setattr("routers.posts._assert_account_owned", _deny)
    resp = client.post(
        "/api/reels/11111111-1111-4111-8111-111111111111/to-post",
        headers=AUTH,
        json={"account_id": "someone-elses-account"},
    )
    assert resp.status_code == 403


def test_to_post_checks_account_ownership_before_insert(monkeypatch):
    job = _job(status="done", output_url="https://cdn/reels/output.mp4")
    checked = {}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/rest/v1/reel_jobs") and request.method == "GET":
            return httpx.Response(200, json=[job])
        if path.endswith("/rest/v1/posts") and request.method == "POST":
            assert checked.get("ok"), "posts insert happened before ownership check"
            return httpx.Response(201, json=[{"id": "post-9", "status": "draft"}])
        if path.endswith("/rest/v1/reel_jobs") and request.method == "PATCH":
            return httpx.Response(200, json=[job])
        raise AssertionError(f"unexpected {request.method} {path}")

    _patch_rest(monkeypatch, handler)

    async def _allow(account_id, user_id):
        assert account_id == "acc-1"
        assert user_id == "test-user"
        checked["ok"] = True

    monkeypatch.setattr("routers.posts._assert_account_owned", _allow)
    resp = client.post("/api/reels/11111111-1111-4111-8111-111111111111/to-post", headers=AUTH, json={"account_id": "acc-1"})
    assert resp.status_code == 200
    assert checked.get("ok")


def test_to_post_creates_draft_with_video_media(monkeypatch):
    job = _job(status="done", output_url="https://cdn/reels/output.mp4")
    created_post = {}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/rest/v1/reel_jobs") and request.method == "GET":
            return httpx.Response(200, json=[job])
        if path.endswith("/rest/v1/posts") and request.method == "POST":
            created_post.update(json.loads(request.content))
            return httpx.Response(201, json=[{**created_post, "id": "post-9"}])
        if path.endswith("/rest/v1/reel_jobs") and request.method == "PATCH":
            return httpx.Response(200, json=[{**job, **json.loads(request.content)}])
        raise AssertionError(f"unexpected {request.method} {path}")

    _patch_rest(monkeypatch, handler)

    async def _allow(account_id, user_id):
        return None

    monkeypatch.setattr("routers.posts._assert_account_owned", _allow)
    resp = client.post("/api/reels/11111111-1111-4111-8111-111111111111/to-post", headers=AUTH, json={"account_id": "acc-1"})
    assert resp.status_code == 200
    assert resp.json() == {"post_id": "post-9", "status": "draft"}
    # The reel plugs into the existing media mechanism: video URL in image_url.
    assert created_post["image_url"] == "https://cdn/reels/output.mp4"
    assert created_post["content"] == "хук"  # falls back to hook text
    assert created_post["platform"] == "telegram"
    assert created_post["status"] == "draft"


# --- ошибки PostgREST не должны превращаться в 500 -------------------------
#
# Раньше _get_owned_job/_patch_job/list_jobs вызывали resp.raise_for_status(),
# httpx.HTTPStatusError никто не ловил, и наружу уходил 500 на всё подряд:
# протухший токен, мусор в пути, любая ошибка Supabase.

def test_get_job_rejects_non_uuid_with_404():
    """GET /api/reels/jobs — не эндпоинт, а /{job_id} с job_id='jobs'.
    В проде отдавал 500: PostgREST ругался 400 на не-uuid в колонке uuid."""
    resp = client.get("/api/reels/jobs", headers=AUTH)
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Reel job not found"


def test_get_job_requires_auth():
    """Без токена — 401, а не 500 и не 404 от пустой выборки под анон-ключом."""
    resp = client.get(f"/api/reels/{JOB_ID}")
    assert resp.status_code == 401


def test_get_job_maps_expired_token_to_401(monkeypatch):
    """Токен прошёл локальную проверку, но Supabase его отверг."""
    def handler(request):
        return httpx.Response(401, json={"message": "JWT expired"})

    _patch_rest(monkeypatch, handler)
    resp = client.get(f"/api/reels/{JOB_ID}", headers=AUTH)
    assert resp.status_code == 401


def test_get_job_maps_supabase_failure_to_502_without_leaking(monkeypatch):
    """Ошибку БД отдаём как 502, а текст PostgREST наружу не выносим."""
    def handler(request):
        return httpx.Response(500, json={"message": 'relation "reel_jobs" does not exist'})

    _patch_rest(monkeypatch, handler)
    resp = client.get(f"/api/reels/{JOB_ID}", headers=AUTH)
    assert resp.status_code == 502
    assert "reel_jobs" not in resp.text


def test_configure_rejects_non_uuid_with_404():
    """_validate_job_id стоит в _get_owned_job, значит прикрыт не только GET."""
    resp = client.post("/api/reels/not-a-uuid/configure", headers=AUTH,
                       json={"hook_text": "X"})
    assert resp.status_code == 404


def test_list_jobs_maps_supabase_failure_to_502(monkeypatch):
    def handler(request):
        return httpx.Response(503, json={"message": "upstream down"})

    _patch_rest(monkeypatch, handler)
    resp = client.get("/api/reels/", headers=AUTH)
    assert resp.status_code == 502
