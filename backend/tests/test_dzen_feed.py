"""Генерация RSS-ленты для Дзена и автотест на обязательные теги.

check_feed() — машинная версия требований из docs/dzen-integration.md: каждая
сгенерированная лента в этих тестах обязана проходить её без замечаний.
"""

from xml.etree import ElementTree as ET

import pytest

from services.dzen_feed import (
    FEED_LIMIT,
    NS_CONTENT,
    NS_MEDIA,
    build_feed,
    check_feed,
    content_to_html,
    render_post_page,
)
from services.dzen_meta import normalize_dzen_meta

CHANNEL = {
    "title": "Грань Эстетика",
    "link": "https://dzen.ru/granestetica",
    "description": "Грань Эстетика",
    "self_url": "https://publisher.vyud.tech/api/dzen/feed/" + "t" * 43 + ".xml",
}
COVER = "https://cdn.example.com/covers/peeling.webp"
ARTICLE_TEXT = (
    "Осенний пилинг: что важно знать.\n\n"
    + "Осень — лучшее время для пилингов: солнце мягче, кожа восстанавливается спокойнее. " * 5
    + "\n\nЗаписаться можно в студии."
)


def _link(post, meta):
    return meta.get("canonical_url") or f"https://publisher.vyud.tech/api/dzen/p/{post['id']}"


def _post(post_id="11111111-1111-1111-1111-111111111111", content=ARTICLE_TEXT, meta=None, **extra):
    row = {
        "id": post_id,
        "content": content,
        "image_url": None,
        "dzen_meta": meta if meta is not None else {"format": "article", "title": "Осенний пилинг", "cover_url": COVER},
        "published_at": "2026-10-18T09:30:00+00:00",
    }
    row.update(extra)
    return row


def _items(xml: str):
    return ET.fromstring(xml.encode("utf-8")).find("channel").findall("item")


def test_article_with_cover():
    xml = build_feed(CHANNEL, [_post()], _link)
    assert check_feed(xml) == []

    (item,) = _items(xml)
    assert item.findtext("title") == "Осенний пилинг"
    assert item.findtext("link") == "https://publisher.vyud.tech/api/dzen/p/11111111-1111-1111-1111-111111111111"
    assert item.find("guid").get("isPermaLink") == "false"
    assert item.findtext("pubDate") == "Sun, 18 Oct 2026 09:30:00 +0000"
    categories = [c.text for c in item.findall("category")]
    assert categories == ["format-article", "index-index", "comment-all"]
    enclosure = item.find("enclosure")
    assert enclosure.get("url") == COVER
    assert enclosure.get("type") == "image/webp"
    rating = item.find(f"{{{NS_MEDIA}}}rating")
    assert (rating.text, rating.get("scheme")) == ("nonadult", "urn:simple")
    body = item.findtext(f"{{{NS_CONTENT}}}encoded")
    assert body.startswith("<p>Осенний пилинг: что важно знать.</p><p>Осень")


def test_short_post_title_from_first_line_and_flags():
    post = _post(
        content="Свободные окна на пятницу!\nПишите в директ.",
        meta={"format": "post", "comments": "subscribers", "index": False, "draft": True, "adult": False},
    )
    xml = build_feed(CHANNEL, [post], _link)
    assert check_feed(xml) == []

    (item,) = _items(xml)
    assert item.findtext("title") == "Свободные окна на пятницу!"
    assert [c.text for c in item.findall("category")] == [
        "format-post", "index-noindex", "comment-subscribers", "native-draft",
    ]
    assert item.find("enclosure") is None
    assert item.findtext(f"{{{NS_CONTENT}}}encoded") == "<p>Свободные окна на пятницу!<br>Пишите в директ.</p>"


def test_special_chars_and_html_in_text_are_escaped():
    nasty = (
        'Цены & скидки <b>до 50%</b> "только" сегодня\n'
        "<script>alert('x')</script> ]]> конец CDATA\x07\x0b и управляющие символы"
    )
    post = _post(
        content=nasty,
        meta={"format": "post", "title": 'Акция <i>"&"</i>', "description": "Лид <img src=x onerror=alert(1)>"},
    )
    xml = build_feed(CHANNEL, [post], _link)
    # Лента остаётся валидным XML, несмотря на \x07 и "]]>" в тексте.
    assert check_feed(xml) == []

    (item,) = _items(xml)
    assert item.findtext("title") == 'Акция <i>"&"</i>'  # текст, не разметка
    body = item.findtext(f"{{{NS_CONTENT}}}encoded")
    assert "<script>" not in body
    assert "&lt;script&gt;alert('x')&lt;/script&gt;" in body
    assert "&lt;b&gt;до 50%&lt;/b&gt;" in body
    assert "Цены &amp; скидки" in body
    assert "\x07" not in body and "\x0b" not in body
    assert "]]&gt; конец CDATA" in body
    assert "&lt;img" in item.findtext("description")


def test_empty_feed_is_valid():
    xml = build_feed(CHANNEL, [], _link)
    assert _items(xml) == []
    assert check_feed(xml) == []
    assert 'xmlns:content="http://purl.org/rss/1.0/modules/content/"' in xml
    assert "<atom:link" in xml


def test_broken_meta_post_is_skipped_not_breaking_feed():
    skipped = []
    posts = [
        _post(post_id="bad-1", meta={"format": "story"}),
        _post(post_id="bad-2", published_at=None),
        _post(post_id="good-1"),
    ]
    xml = build_feed(CHANNEL, posts, _link, on_skip=lambda p, e: skipped.append(p["id"]))
    assert [i.findtext("guid") for i in _items(xml)] == ["good-1"]
    assert skipped == ["bad-1", "bad-2"]
    assert check_feed(xml) == []


def test_canonical_url_used_as_link():
    post = _post(meta={"format": "post", "canonical_url": "https://granestetica.ru/blog/peeling"})
    (item,) = _items(build_feed(CHANNEL, [post], _link))
    assert item.findtext("link") == "https://granestetica.ru/blog/peeling"


def test_feed_limit():
    posts = [_post(post_id=f"p-{n}") for n in range(FEED_LIMIT + 5)]
    assert len(_items(build_feed(CHANNEL, posts, _link))) == FEED_LIMIT


def test_content_to_html_paragraphs():
    assert content_to_html("a\r\nb\n\n\n c ") == "<p>a<br>b</p><p>c</p>"
    assert content_to_html("   ") == ""


def test_post_page_escapes_text():
    post = _post(content="<script>x</script>")
    meta = normalize_dzen_meta({"format": "post"}, post["content"])
    page = render_post_page(post, meta, "Грань <Эстетика>")
    assert "<script>x" not in page
    assert "&lt;script&gt;" in page
    assert "Грань &lt;Эстетика&gt;" in page


# ───────────── автотест: check_feed ловит нарушения требований ─────────────


def _valid_xml() -> str:
    return build_feed(CHANNEL, [_post()], _link)


@pytest.mark.parametrize(
    "mutate,expected",
    [
        (lambda x: x.replace(' xmlns:media="http://search.yahoo.com/mrss/"', ""), "xmlns:media"),
        (lambda x: x.replace("<language>ru</language>", ""), "<language>"),
        (lambda x: x.replace('<guid isPermaLink="false">11111111-1111-1111-1111-111111111111</guid>', ""), "<guid>"),
        (lambda x: x.replace("<pubDate>Sun, 18 Oct 2026 09:30:00 +0000</pubDate>", "<pubDate>2026-10-18</pubDate>"), "RFC 822"),
        (lambda x: x.replace("<category>format-article</category>", ""), "format-article|format-post"),
        (lambda x: x.replace(">nonadult<", ">kids<"), "media:rating"),
        (lambda x: x.replace('scheme="urn:simple"', 'scheme="x"'), "urn:simple"),
        (lambda x: x.replace("<category>comment-all</category>", "<category>comment-everyone</category>"), "comment-"),
        (lambda x: x.replace("/api/dzen/p/11111111-1111-1111-1111-111111111111<", "/api/dzen/p/1?utm=1<"), "без параметров"),
        (lambda x: x.replace('type="image/webp"', 'type="video/mp4"'), "картинкой"),
        (lambda x: x.replace("<p>Осенний", "<iframe></iframe><p>Осенний"), "iframe"),
        (lambda x: x.replace("</channel>", "<item><title>x</title></item></channel>"), "content:encoded"),
        (lambda x: x.replace("<rss ", "<rss foo ", 1), "не парсится"),
    ],
)
def test_check_feed_catches_violations(mutate, expected):
    xml = _valid_xml()
    mutated = mutate(xml)
    assert mutated != xml, "мутация не применилась — тест ничего не проверяет"
    problems = check_feed(mutated)
    assert any(expected in p for p in problems), problems


def test_check_feed_duplicate_guid():
    xml = build_feed(CHANNEL, [_post(post_id="same"), _post(post_id="same")], _link)
    assert any("повторяется" in p for p in check_feed(xml))


def test_check_feed_short_article():
    # Подделываем статью короче минимума мимо normalize_dzen_meta.
    xml = build_feed(CHANNEL, [_post(content="x" * 400)], _link).replace("x" * 400, "x" * 10)
    assert any("короче" in p for p in check_feed(xml))
