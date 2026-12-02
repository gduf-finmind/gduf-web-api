"""官网正文纯文本提取。"""

import re
from collections.abc import Iterator

from bs4 import CData, NavigableString, Tag
from tinycss2 import parse_blocks_contents  # type: ignore[import-untyped]
from tinycss2.ast import Declaration, IdentToken, WhitespaceToken  # type: ignore[import-untyped]

_HTML_SPACE = re.compile(r"[ \t\r\n\f]+")
_DISPLAY_OUTSIDE = frozenset(("block", "inline", "run-in"))
_DISPLAY_FLOW = frozenset(("flow", "flow-root"))
_DISPLAY_INSIDE = _DISPLAY_FLOW | {"flex", "grid", "table", "ruby", "math"}
_DISPLAY_KEYWORDS = _DISPLAY_OUTSIDE | _DISPLAY_INSIDE | {"list-item"}
_INLINE_DISPLAY = frozenset(
    ("inline-block", "inline-flex", "inline-grid", "inline-table", "contents", "initial", "unset")
)
_TAG_DEFAULT_DISPLAY = frozenset(
    (
        "inherit", "revert", "revert-layer",
        "table-row-group", "table-header-group", "table-footer-group", "table-row",
        "table-cell", "table-column-group", "table-column", "table-caption",
        "ruby-base", "ruby-text", "ruby-base-container", "ruby-text-container",
    )
)
_BLOCK_ELEMENTS = frozenset(
    (
        "address", "article", "aside", "blockquote", "dd", "div", "dl", "dt",
        "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6",
        "header", "hr", "li", "main", "ol", "p", "pre", "section", "table",
        "td", "th", "tr", "ul",
    )
)


def _display_role(words: list[str]) -> str | None:
    """校验 display 声明值并提取正文分隔所需的外部布局。

    多关键字允许交换顺序。外部和内部布局最多各出现一次。列表项只能搭配流式布局。
    无效值返回 None。依赖标签语义的有效值返回空字符串。
    """
    if not words:
        return None
    if len(words) == 1:
        value = words[0]
        if value == "none":
            return value
        if value in _INLINE_DISPLAY:
            return "inline"
        if value in _TAG_DEFAULT_DISPLAY:
            return ""

    keywords = set(words)
    outside = keywords & _DISPLAY_OUTSIDE
    inside = keywords & _DISPLAY_INSIDE
    if (
        keywords - _DISPLAY_KEYWORDS
        or len(words) != len(keywords)
        or len(outside) > 1
        or len(inside) > 1
    ):
        return None
    if "list-item" in keywords and inside - _DISPLAY_FLOW:
        return None
    if outside:
        return "block" if "block" in outside else "inline"
    return "inline" if "ruby" in inside else "block"


def _display(element: Tag) -> str:
    """在有效声明中优先采用最后一条重要声明。否则采用最后一条普通声明。

    没有可用的显式布局时返回空字符串。正文提取按标签的语义决定是否分隔。
    """
    style = str(element.get("style") or "")
    if not style:
        return ""
    declarations = parse_blocks_contents(style, skip_comments=True, skip_whitespace=True)
    normal = None
    for declaration in reversed(declarations):
        if not isinstance(declaration, Declaration) or declaration.lower_name != "display":
            continue
        tokens = [token for token in declaration.value if not isinstance(token, WhitespaceToken)]
        words = [token.lower_value for token in tokens if isinstance(token, IdentToken)]
        if len(tokens) != len(words):
            continue
        role = _display_role(words)
        if role is None:
            continue
        if declaration.important:
            return role
        if normal is None:
            normal = role
    return normal or ""


def _text_parts(container: Tag, preserve_line_breaks: bool) -> Iterator[str]:
    """按原顺序读取可见文本。块级结构和显式换行处插入分隔。

    行内标签的边界直接拼接文本。日期和姓名可能由多个行内标签包裹。
    普通 HTML 源码的换行和缩进按浏览器规则折叠。预格式化文本保留行内空白。
    """
    for child in container.children:
        if type(child) in (NavigableString, CData):
            yield str(child) if preserve_line_breaks else _HTML_SPACE.sub(" ", str(child))
        elif isinstance(child, Tag):
            display = _display(child)
            if display == "none":
                continue
            if child.name == "br":
                yield "\n"
                continue
            block = display == "block" or (child.name in _BLOCK_ELEMENTS and not display)
            if block:
                yield "\n"
            if child.name == "pre":
                yield child.get_text()
            else:
                yield from _text_parts(child, preserve_line_breaks)
            if block:
                yield "\n"


def article_text(body: Tag, *, preserve_line_breaks: bool = False) -> str:
    """把已清理的正文节点转换为纯文本。输出保留段落边界并去掉空行。

    富文本公告的同一段内可能包含分行名单。调用方可保留这些文本换行。
    """
    parts: list[str] = []
    for part in _text_parts(body, preserve_line_breaks):
        if parts and parts[-1].endswith(" ") and part.startswith(" "):
            part = part.lstrip(" ")
        if part:
            parts.append(part)
    return "\n".join(line for raw in "".join(parts).split("\n") if (line := raw.strip()))
