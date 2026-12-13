"""Водяная метка бесплатного тарифа.

Бесплатный пользователь (users.tier 'free' и нет купленных пак-кредитов
extra_*_credits — так биллинг отличает платное от бесплатного, см.
services/billing.py и миграцию 002) публикует текст с меткой
«created with VYUD Publisher» в конце. Платные тарифы (подписка pro/business
или купленный пак) — без метки. Повторная публикация того же поста (ретрай)
метку не дублирует. Instagram и другие нетекстовые платформы не трогаются.
"""

import pytest

from services import scheduler, watermark
from services.watermark import WATERMARK_LINE, WATERMARK_PLATFORMS, has_watermark


def _billing_row(tier="free", text=0, plan=0, image=0):
    return {
        "tier": tier,
        "extra_text_credits": text,
        "extra_plan_credits": plan,
        "extra_image_credits": image,
    }


def _patch_billing(monkeypatch, row):
    """Подменить чтение строки users, чтобы не ходить по сети.

    Возвращает журнал user_ids — тесты проверяют, что биллинг вообще
    читался (или не читался) для данного пути публикации.
    """
    calls = {"user_ids": []}

    async def fake_fetch(user_id):
        calls["user_ids"].append(user_id)
        return row

    monkeypatch.setattr(watermark, "_fetch_user_billing_row", fake_fetch)
    return calls


# --- сам watermark._apply_watermark ---------------------------------------


@pytest.mark.asyncio
async def test_free_user_gets_watermark_at_the_end(monkeypatch):
    _patch_billing(monkeypatch, _billing_row(tier="free"))

    out = await watermark._apply_watermark("user-1", "Привет, мир!")

    assert out == "Привет, мир!\n\n" + WATERMARK_LINE
    assert out.endswith(WATERMARK_LINE)


@pytest.mark.asyncio
@pytest.mark.parametrize("tier", ["pro", "business"])
async def test_paid_subscription_gets_no_watermark(monkeypatch, tier):
    _patch_billing(monkeypatch, _billing_row(tier=tier))

    content = "Платный пост"
    out = await watermark._apply_watermark("user-1", content)

    assert out == content
    assert WATERMARK_LINE not in out


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["text", "plan", "image"])
async def test_pack_purchase_gets_no_watermark(monkeypatch, field):
    # Купленный пак — платные кредиты на строке users при тире 'free'.
    row = _billing_row(tier="free")
    row[f"extra_{field}_credits"] = 5
    _patch_billing(monkeypatch, row)

    content = "Пост после покупки пака"
    out = await watermark._apply_watermark("user-1", content)

    assert out == content


@pytest.mark.asyncio
async def test_watermark_is_not_duplicated_on_repeated_application(monkeypatch):
    _patch_billing(monkeypatch, _billing_row(tier="free"))

    first = await watermark._apply_watermark("user-1", "Hello")
    second = await watermark._apply_watermark("user-1", first)

    assert second == first
    assert second.count(WATERMARK_LINE) == 1


def test_has_watermark_detects_the_line():
    assert not has_watermark("обычный текст")
    assert has_watermark(f"текст\n\n{WATERMARK_LINE}")
    assert not has_watermark("")


@pytest.mark.asyncio
async def test_billing_read_failure_means_no_watermark(monkeypatch):
    # _fetch_user_billing_row возвращает None при сбое чтения (Supabase
    # недоступен) — метку ставить нельзя: ометканный платный пост ретрай
    # уже не исправит, а бесплатный получит метку при следующей публикации.
    _patch_billing(monkeypatch, None)

    out = await watermark._apply_watermark("user-1", "Бесплатный пост")

    assert out == "Бесплатный пост"


@pytest.mark.asyncio
async def test_missing_user_id_means_no_watermark(monkeypatch):
    calls = _patch_billing(monkeypatch, _billing_row(tier="free"))

    out = await watermark._apply_watermark(None, "Пост без владельца")

    assert out == "Пост без владельца"
    assert calls["user_ids"] == []  # биллинг даже не читался
    assert out == "Пост без владельца"
    assert calls["user_ids"] == []  # биллинг даже не читался


# --- общий путь публикации: scheduler._publish_post -----------------------


class _FakeProvider:
    def __init__(self):
        self.published_contents = []

    async def publish(self, content, image_url=None):
        self.published_contents.append(content)

        from services.providers.base import PostResult

        return PostResult(platform_post_id="123", raw={})


def _patch_scheduler(monkeypatch, provider):
    async def fake_claim_post(post_id):
        return True

    async def fake_fetch_account(account_id):
        return {"id": account_id, "platform": "telegram"}

    async def fake_update_post(post_id, data):
        pass

    monkeypatch.setattr(scheduler, "_claim_post", fake_claim_post)
    monkeypatch.setattr(scheduler, "_fetch_account", fake_fetch_account)
    monkeypatch.setattr(scheduler, "_update_post", fake_update_post)
    monkeypatch.setattr(
        scheduler, "get_provider", lambda platform, account, post=None: provider
    )


def _post(platform="telegram", content="Мой пост", user_id="user-1"):
    return {
        "id": "post-1",
        "platform": platform,
        "content": content,
        "user_id": user_id,
        "account_id": "acc-1",
        "retry_count": 0,
    }


@pytest.mark.asyncio
async def test_publish_post_stamps_the_watermark_once(monkeypatch):
    _patch_billing(monkeypatch, _billing_row(tier="free"))
    provider = _FakeProvider()
    _patch_scheduler(monkeypatch, provider)

    post = _post()
    await scheduler._publish_post(post)

    assert len(provider.published_contents) == 1
    sent = provider.published_contents[0]
    assert sent.count(WATERMARK_LINE) == 1
    assert sent.endswith(WATERMARK_LINE)
    # Метка применяется к тому, что уходит в платформу, но не переписывает
    # сохранённый пост в БД (она была бы видна пользователю в редакторе).
    assert post["content"] == "Мой пост"


@pytest.mark.asyncio
async def test_retry_does_not_duplicate_the_watermark(monkeypatch):
    _patch_billing(monkeypatch, _billing_row(tier="free"))
    provider = _FakeProvider()
    _patch_scheduler(monkeypatch, provider)

    # Ретрай — это повторный прогон того же сохранённого поста через
    # _publish_post (без метки в БД): каждая попытка уходит с РОВНО одной
    # меткой, вторая к первой не добавляется.
    await scheduler._publish_post(_post())
    await scheduler._publish_post(_post())

    assert len(provider.published_contents) == 2
    for sent in provider.published_contents:
        assert sent.count(WATERMARK_LINE) == 1
        assert sent.endswith(WATERMARK_LINE)
    assert provider.published_contents[0] == provider.published_contents[1]


@pytest.mark.asyncio
async def test_already_watermarked_content_is_not_marked_again(monkeypatch):
    _patch_billing(monkeypatch, _billing_row(tier="free"))
    provider = _FakeProvider()
    _patch_scheduler(monkeypatch, provider)

    content = f"Мой пост\n\n{WATERMARK_LINE}"
    await scheduler._publish_post(_post(content=content))

    assert provider.published_contents == [content]


@pytest.mark.asyncio
@pytest.mark.parametrize("tier", ["pro", "business"])
async def test_paid_user_publishes_without_watermark(monkeypatch, tier):
    _patch_billing(monkeypatch, _billing_row(tier=tier))
    provider = _FakeProvider()
    _patch_scheduler(monkeypatch, provider)

    await scheduler._publish_post(_post())

    assert provider.published_contents == ["Мой пост"]


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["instagram", "blog", "ok"])
async def test_non_text_platforms_are_never_marked(monkeypatch, platform):
    # Бесплатный пользователь, но платформа вне списка текстовых — метка
    # не ставится и биллинг даже не читается (Instagram не трогаем).
    calls = _patch_billing(monkeypatch, _billing_row(tier="free"))
    provider = _FakeProvider()
    _patch_scheduler(monkeypatch, provider)

    await scheduler._publish_post(_post(platform=platform))

    assert provider.published_contents == ["Мой пост"]
    assert calls["user_ids"] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", sorted(WATERMARK_PLATFORMS))
async def test_every_text_platform_gets_the_mark(monkeypatch, platform):
    _patch_billing(monkeypatch, _billing_row(tier="free"))
    provider = _FakeProvider()
    _patch_scheduler(monkeypatch, provider)

    await scheduler._publish_post(_post(platform=platform))

    assert provider.published_contents[0].endswith(WATERMARK_LINE)