"""Валидация posts.dzen_meta — services/dzen_meta.normalize_dzen_meta."""

import pytest

from services.dzen_meta import (
    ARTICLE_MIN_CHARS,
    POST_MAX_CHARS,
    DzenMetaError,
    normalize_dzen_meta,
)

LONG = "Абзац про уход за кожей. " * 20  # > 300 знаков
COVER = "https://cdn.example.com/cover.jpg"


def _problems(meta, content=LONG, image_url=None) -> str:
    with pytest.raises(DzenMetaError) as exc:
        normalize_dzen_meta(meta, content, image_url)
    return str(exc.value)


def test_article_defaults():
    meta = normalize_dzen_meta({"format": "article", "title": "  Заголовок  ", "cover_url": COVER}, LONG)
    assert meta == {
        "format": "article",
        "title": "Заголовок",
        "cover_url": COVER,
        "description": "",
        "index": True,
        "comments": "all",
        "adult": False,
        "draft": False,
        "canonical_url": None,
    }


def test_post_minimal_without_title_and_cover():
    meta = normalize_dzen_meta({"format": "post"}, "Коротко: запись открыта.")
    assert meta["format"] == "post"
    assert meta["title"] == ""
    assert meta["cover_url"] is None


def test_cover_falls_back_to_post_image():
    meta = normalize_dzen_meta({"format": "article", "title": "T"}, LONG, image_url=COVER)
    assert meta["cover_url"] == COVER


def test_missing_meta():
    assert "dzen_meta" in _problems(None)


def test_bad_format():
    assert "format" in _problems({"format": "story"})


def test_article_requires_title_and_cover_reported_together():
    msg = _problems({"format": "article"})
    assert "title" in msg
    assert "обложка" in msg


def test_article_too_short():
    msg = _problems({"format": "article", "title": "T", "cover_url": COVER}, content="Коротко.")
    assert str(ARTICLE_MIN_CHARS) in msg


def test_whitespace_does_not_inflate_article_length():
    # 330 «сырых» символов, но знаков в них ~220: пустые строки — один пробел.
    padded = ("слово\n\n\n\n" * 60)[:330]
    assert len(padded) > ARTICLE_MIN_CHARS
    msg = _problems({"format": "article", "title": "T", "cover_url": COVER}, content=padded)
    assert "короче" in msg


def test_post_too_long():
    msg = _problems({"format": "post"}, content="я" * (POST_MAX_CHARS + 1))
    assert "format=article" in msg


def test_empty_content():
    assert "пустой" in _problems({"format": "post"}, content="   ")


def test_unknown_keys_rejected():
    assert "neizvestnoe" in _problems({"format": "post", "neizvestnoe": 1})


def test_non_https_cover_rejected():
    assert "cover_url" in _problems({"format": "post", "cover_url": "http://example.com/a.jpg"})
    assert "cover_url" in _problems({"format": "post", "cover_url": "/media/a.jpg"})


def test_canonical_url_without_params():
    assert "canonical_url" in _problems(
        {"format": "post", "canonical_url": "https://granestetica.ru/a?utm_source=dzen"}
    )
    meta = normalize_dzen_meta({"format": "post", "canonical_url": "https://granestetica.ru/a"}, "Текст")
    assert meta["canonical_url"] == "https://granestetica.ru/a"


@pytest.mark.parametrize("key", ["index", "adult", "draft"])
def test_flags_must_be_bool(key):
    assert key in _problems({"format": "post", key: "yes"}, content="Текст")


def test_comments_mode():
    assert "comments" in _problems({"format": "post", "comments": "friends"}, content="Текст")
    meta = normalize_dzen_meta({"format": "post", "comments": "none", "draft": True}, "Текст")
    assert meta["comments"] == "none"
    assert meta["draft"] is True


def test_meta_must_be_object():
    assert "объектом" in _problems(["format", "post"])
