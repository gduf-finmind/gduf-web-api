"""适配法学院官网(flx.gduf.edu.cn)。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from gduf_web_api.adapters.vsb import (
    _AUTHOR_TIME_RE,
    VsbAdapter,
    _absolute,
    _clean_text,
    _download_attachments,
    _parse_date,
    people_em_name,
    row_kjx,
)

if TYPE_CHECKING:
    from datetime import date

    from bs4 import BeautifulSoup, Tag

    from gduf_web_api.client import GdufClient

HOST = "flx.gduf.edu.cn"


class FxAdapter(VsbAdapter):
    """读取法学院的文章栏目、教师目录和静态正文。"""

    code = "fx"

    def __init__(self, client: GdufClient) -> None:
        super().__init__(
            client,
            base_url=f"https://{HOST}/",
            host=HOST,
            article_paths={
                "xwzx": "tzgg/xwzx.htm",
                "tzgg": "tzgg/tzgg.htm",
                "zyjx": "zyjx/zyjx.htm",
                "xsky": "xsky/xsky.htm",
                "dthd": "dtjs/dthd.htm",
                "xghd": "xssw/xghd.htm",
                "jgsz": "xygk/jgsz.htm",
                "xrld": "xygk/xrld.htm",
            },
            article_row_parser=row_kjx,
            people_paths={"jsml": "szdw/jsml.htm"},
            people_row_parser=people_em_name,
            content_paths={"xyjj": "xygk/xyjj.htm"},
        )

    def _resolve_title(self, soup: BeautifulSoup, body: Tag) -> str | None:
        # 文章标题下方的 h3 是元数据,直接定位标题可避免将日期当成标题。
        title_node = soup.select_one(".tr-title > h1")
        if title_node is not None:
            title = _clean_text(title_node.get_text(" ", strip=True))
            if title:
                return title
        return super()._resolve_title(soup, body)

    def _parse_meta(
        self, soup: BeautifulSoup, page_url: str
    ) -> tuple[date | None, str | None, int | None, str | None, str | None]:
        # 点击数由脚本加载,静态 HTML 仅提供作者和发布日期。
        meta = soup.select_one(".tr-title > h3")
        match = _AUTHOR_TIME_RE.search(meta.get_text(" ", strip=True)) if meta else None
        published_at = _parse_date(match.group(2)) if match else None
        author = _clean_text(match.group(1)) if match else None

        adjacent: dict[str, str | None] = {}
        for heading in soup.select(".tr-bom > h5"):
            link = heading.select_one("a[href]")
            if link is not None:
                label = heading.get_text(strip=True).split("\uff1a", 1)[0]
                adjacent[label] = _absolute(page_url, str(link["href"]))
        return published_at, author, None, adjacent.get("上一篇"), adjacent.get("下一篇")

    def _extra_attachments(self, soup: BeautifulSoup, page_url: str) -> tuple[str, ...]:
        # VSB 把部分附件放在正文容器外,下载地址也没有文件扩展名。
        return _download_attachments(soup, page_url)
