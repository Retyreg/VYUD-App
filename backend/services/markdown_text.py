"""Markdown → плоский текст для соцсетей.

Один и тот же текст хранится как markdown (для сайта) и уходит в Telegram /
LinkedIn / VK плоским. Разметка там либо не поддерживается, либо отображается
буквально — «**жирный**» со звёздочками читатель видит как опечатку.

Главное правило, ради которого функция вообще существует: инлайновая ссылка
`[текст](url)` в соцсетях бесполезна — кликнуть не по чему. Текст остаётся в
абзаце, а полный URL выносится отдельной строкой сразу под абзацем.
"""

import re

# Порядок обработки внутри строки важен: картинки съедаются раньше ссылок
# (иначе `![alt](src)` распознается как ссылка и её src уедет отдельной
# строкой), а выделение снимается уже после — иначе `**[текст](url)**`
# развалится на полпути.
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
_AUTOLINK_RE = re.compile(r"<(https?://[^>\s]+)>")

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*)$")
_HR_RE = re.compile(r"^\s{0,3}([-*_])\s*(?:\1\s*){2,}$")
_QUOTE_RE = re.compile(r"^\s*>\s?")
_BULLET_RE = re.compile(r"^(\s*)[-*+]\s+")
_ORDERED_RE = re.compile(r"^(\s*)(\d+)[.)]\s+")

# `**` и `__` снимаются раньше одиночных, иначе от «**жирный**» останутся
# осиротевшие звёздочки. У `_` обязательны границы слова: без этого
# snake_case_имя превратилось бы в «snake case имя».
_EMPHASIS_PATTERNS = [
    re.compile(r"\*\*(.+?)\*\*", re.S),
    re.compile(r"(?<!\w)__(.+?)__(?!\w)", re.S),
    re.compile(r"~~(.+?)~~", re.S),
    re.compile(r"(?<!\*)\*(?!\s)([^*\n]+?)(?<!\s)\*(?!\*)"),
    re.compile(r"(?<!\w)_(?!\s)([^_\n]+?)(?<!\s)_(?!\w)"),
]
_CODE_SPAN_RE = re.compile(r"`+([^`\n]+)`+")


def markdown_to_plain_text(md: str) -> str:
    """Свести markdown к тексту, пригодному для отправки в соцсеть.

    Заголовки становятся обычными строками, выделение и обратные кавычки
    снимаются, списки сохраняют маркеры «-» и «1.», а URL из инлайновых ссылок
    выносятся отдельными строками под своим абзацем — в порядке появления и без
    повторов.
    """
    if not md:
        return ""

    out: list[str] = []
    block: list[str] = []
    block_urls: list[str] = []
    in_fence = False

    def flush_block() -> None:
        """Закрыть абзац: сначала его строки, следом собранные из него ссылки."""
        if not block and not block_urls:
            return
        out.extend(block)
        out.extend(block_urls)
        block.clear()
        block_urls.clear()

    for raw_line in md.replace("\r\n", "\n").split("\n"):
        if _FENCE_RE.match(raw_line):
            # Сам забор не нужен, а код внутри — нужен как есть. Внутри забора
            # ничего не переписываем: `#`, `*` и `_` там значат себя.
            in_fence = not in_fence
            continue

        if in_fence:
            block.append(raw_line)
            continue

        if not raw_line.strip():
            flush_block()
            if out and out[-1] != "":
                out.append("")
            continue

        line = _QUOTE_RE.sub("", raw_line)

        if _HR_RE.match(line):
            continue

        heading = _HEADING_RE.match(line)
        if heading:
            # Заголовок — самостоятельный блок с двух сторон. Слева: он
            # закрывает предыдущий абзац, и ссылки того абзаца должны уйти до
            # заголовка, а не после, иначе окажутся под чужим текстом. Справа:
            # markdown разрешает начать текст сразу со следующей строки, но в
            # плоском виде это слиплось бы с заголовком в один абзац.
            flush_block()
            if out and out[-1] != "":
                out.append("")
            text, urls = _strip_inline(heading.group(1))
            out.append(text.rstrip())
            out.extend(urls)
            out.append("")
            continue

        bullet = _BULLET_RE.match(line)
        if bullet:
            line = f"{bullet.group(1)}- {line[bullet.end():]}"
        else:
            ordered = _ORDERED_RE.match(line)
            if ordered:
                line = f"{ordered.group(1)}{ordered.group(2)}. {line[ordered.end():]}"

        line, urls = _strip_inline(line)
        for url in urls:
            if url not in block_urls:
                block_urls.append(url)

        block.append(line.rstrip())

    flush_block()

    # Схлопываем хвостовые и повторяющиеся пустые строки: markdown допускает
    # сколько угодно пустых строк подряд, соцсети — нет.
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _strip_inline(line: str) -> tuple[str, list[str]]:
    """Убрать инлайновую разметку из строки, вернув её и найденные URL."""
    line = _IMAGE_RE.sub("", line)

    urls: list[str] = []

    def take_link(match: re.Match) -> str:
        text, url = match.group(1).strip(), match.group(2).strip()
        if not text:
            # `[](url)` — текста нет, показать нечего: пусть URL останется
            # в строке на своём месте, а не уедет вниз без объяснения.
            return url
        if text == url:
            # Ссылка, подписанная сама собой. Выносить её вниз означало бы
            # напечатать один и тот же адрес дважды подряд.
            return url
        urls.append(url)
        return text

    line = _LINK_RE.sub(take_link, line)
    line = _AUTOLINK_RE.sub(r"\1", line)

    for pattern in _EMPHASIS_PATTERNS:
        line = pattern.sub(r"\1", line)
    line = _CODE_SPAN_RE.sub(r"\1", line)

    return line, urls
