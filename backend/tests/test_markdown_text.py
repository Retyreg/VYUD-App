"""markdown_to_plain_text: то, что уходит в Telegram / LinkedIn / VK.

Соцсети либо не понимают markdown, либо показывают его буквально, поэтому
проверяется не «примерно похоже», а точный текст: лишняя звёздочка или
съеденный перенос строки — это то, что увидит читатель.
"""

from services.markdown_text import markdown_to_plain_text as to_plain


def test_headings_become_plain_lines():
    md = "# Первый\n\nтекст\n\n## Второй\n\nещё текст\n\n### Третий"
    assert to_plain(md) == "Первый\n\nтекст\n\nВторой\n\nещё текст\n\nТретий"


def test_heading_without_blank_line_before_text_still_separates():
    assert to_plain("## Заголовок\nсразу текст") == "Заголовок\n\nсразу текст"


def test_bold_and_italic_markers_are_removed():
    md = "**жирный**, __тоже жирный__, *курсив*, _тоже курсив_, ~~зачёркнутый~~"
    assert to_plain(md) == "жирный, тоже жирный, курсив, тоже курсив, зачёркнутый"


def test_bold_inside_a_word_boundary_is_handled():
    assert to_plain("это **очень** важно") == "это очень важно"


def test_snake_case_survives_underscore_stripping():
    """Подчёркивания внутри слова — это имя переменной, а не курсив."""
    assert to_plain("параметр reading_time_min и next_retry_at") == (
        "параметр reading_time_min и next_retry_at"
    )


def test_inline_code_loses_backticks_but_keeps_content():
    assert to_plain("вызови `markdown_to_plain_text(md)` перед отправкой") == (
        "вызови markdown_to_plain_text(md) перед отправкой"
    )


def test_nested_lists_keep_markers_and_indentation():
    md = "- первый\n  - вложенный\n    - глубже\n- второй\n\n1. раз\n2. два\n   1. два-один"
    assert to_plain(md) == (
        "- первый\n  - вложенный\n    - глубже\n- второй\n\n1. раз\n2. два\n   1. два-один"
    )


def test_star_bullets_are_normalised_to_dashes():
    """`*` как маркер списка — это дефис, а не курсив."""
    assert to_plain("* один\n* два") == "- один\n- два"


def test_single_link_moves_url_under_the_paragraph():
    md = "Разобрал это в [статье про evals](https://vatyutov.com/ru/blog/evals)."
    assert to_plain(md) == (
        "Разобрал это в статье про evals.\nhttps://vatyutov.com/ru/blog/evals"
    )


def test_several_links_in_one_paragraph_keep_source_order():
    md = (
        "Сравнил [Publisher](https://publisher.vyud.tech) и "
        "[блог](https://vatyutov.com), а потом снова [Publisher](https://publisher.vyud.tech)."
    )
    assert to_plain(md) == (
        "Сравнил Publisher и блог, а потом снова Publisher.\n"
        "https://publisher.vyud.tech\n"
        "https://vatyutov.com"
    )


def test_link_at_end_of_line_does_not_glue_to_the_url():
    md = "Подробности — [здесь](https://vatyutov.com/ru)\nСледующая строка абзаца."
    assert to_plain(md) == (
        "Подробности — здесь\nСледующая строка абзаца.\nhttps://vatyutov.com/ru"
    )


def test_urls_of_one_paragraph_do_not_leak_into_the_next():
    md = "Первый абзац со [ссылкой](https://a.example).\n\nВторой абзац без ссылок."
    assert to_plain(md) == (
        "Первый абзац со ссылкой.\nhttps://a.example\n\nВторой абзац без ссылок."
    )


def test_link_before_a_heading_lands_before_it():
    md = "Абзац со [ссылкой](https://a.example)\n\n## Заголовок\n\nтекст"
    assert to_plain(md) == "Абзац со ссылкой\nhttps://a.example\n\nЗаголовок\n\nтекст"


def test_self_titled_link_is_not_duplicated():
    md = "Сайт: [https://vatyutov.com](https://vatyutov.com)"
    assert to_plain(md) == "Сайт: https://vatyutov.com"


def test_autolink_stays_inline():
    assert to_plain("Пиши на <https://vatyutov.com>") == "Пиши на https://vatyutov.com"


def test_images_disappear_without_leaking_their_source():
    md = "![обложка](https://cdn.example/cover.png)\n\nТекст статьи."
    assert to_plain(md) == "Текст статьи."


def test_link_inside_bold_survives_both_transformations():
    md = "**[Читать статью](https://vatyutov.com/ru)** — рекомендую."
    assert to_plain(md) == "Читать статью — рекомендую.\nhttps://vatyutov.com/ru"


def test_blockquote_marker_is_removed():
    assert to_plain("> цитата\n> вторая строка") == "цитата\nвторая строка"


def test_horizontal_rules_are_dropped():
    assert to_plain("текст\n\n---\n\nещё текст") == "текст\n\nещё текст"


def test_fenced_code_keeps_its_content_verbatim():
    """Внутри забора `#`, `*` и `_` значат себя — переписывать их нельзя."""
    md = "Пример:\n\n```python\n# комментарий\nx = a_b * 2\n```\n\nПосле."
    assert to_plain(md) == "Пример:\n\n# комментарий\nx = a_b * 2\n\nПосле."


def test_empty_input_returns_empty_string():
    assert to_plain("") == ""
    assert to_plain("\n\n \n") == ""


def test_trailing_and_repeated_blank_lines_are_collapsed():
    assert to_plain("первый\n\n\n\nвторой\n\n\n") == "первый\n\nвторой"
