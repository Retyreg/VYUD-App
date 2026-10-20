"""Кросспостинг Telegram → Дзен: какой пост копируется и с какими полями.

Сетевую часть (mirror_to_dzen, PUT /dzen-mirror) проверяют тесты в
test_dzen_api.py; здесь — чистая сборка строки копии.
"""

from services.dzen_mirror import build_mirror_post, mirror_sources

NOW = "2026-10-20T10:00:00+00:00"
DZEN = {"id": "acc-dzen", "config": {"channel_url": "https://dzen.ru/innovatorfaq",
                                     "mirror_from_account_ids": ["acc-tg"]}}
TG_POST = {
    "id": "p-tg",
    "platform": "telegram",
    "account_id": "acc-tg",
    "user_id": "owner",
    "content": "Новый выпуск: как AI меняет поддержку клиентов.\n\nПодробности в канале.",
    "image_url": "https://cdn.example.com/img.png",
}


def test_mirror_post_copies_text_and_image_as_short_post():
    row = build_mirror_post(TG_POST, DZEN, NOW)
    assert row == {
        "content": TG_POST["content"],
        "platform": "dzen",
        "account_id": "acc-dzen",
        "user_id": "owner",
        "status": "scheduled",
        "scheduled_at": NOW,
        "dzen_meta": {"format": "post"},
        "mirrored_from_post_id": "p-tg",
        "image_url": "https://cdn.example.com/img.png",
    }


def test_mirror_post_without_image():
    row = build_mirror_post({**TG_POST, "image_url": None}, DZEN, NOW)
    assert "image_url" not in row


def test_too_long_for_a_post_is_not_mirrored():
    # Дзен превратил бы его в статью, а статье нужен заголовок — не копируем.
    assert build_mirror_post({**TG_POST, "content": "я" * 4001}, DZEN, NOW) is None


def test_empty_post_is_not_mirrored():
    assert build_mirror_post({**TG_POST, "content": "   "}, DZEN, NOW) is None


def test_mirror_sources():
    assert mirror_sources(DZEN) == ["acc-tg"]
    assert mirror_sources({"id": "x", "config": None}) == []
    assert mirror_sources({"id": "x", "config": {"mirror_from_account_ids": ["a", "", None, 7]}}) == ["a", "7"]
