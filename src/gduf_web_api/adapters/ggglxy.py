"""适配公共管理学院官网(gggl.gduf.edu.cn)。"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from gduf_web_api.adapters.vsb import (
    _AUTHOR_TIME_RE,
    VsbAdapter,
    _absolute,
    _clean_text,
    _download_attachments,
    _parse_date,
    people_em_name,
    row_title_only,
)

if TYPE_CHECKING:
    from datetime import date

    from bs4 import BeautifulSoup, Tag

    from gduf_web_api.client import GdufClient
    from gduf_web_api.models import ArticleSummary

HOST = "gggl.gduf.edu.cn"


def _row_with_date(row: Tag, page_url: str, category: str | None) -> ArticleSummary | None:
    # 链接的 title 保留完整标题,日期单独位于链接内的 div 中。
    item = row_title_only(row, page_url, category)
    if item is None:
        return None
    date_node = row.select_one("div.date")
    published_at = _parse_date(date_node.get_text(strip=True)) if date_node else None
    return replace(item, published_at=published_at)


class GgglxyAdapter(VsbAdapter):
    """读取公共管理学院的文章栏目、教师目录和静态正文。"""

    code = "ggglxy"

    def __init__(self, client: GdufClient) -> None:
        super().__init__(
            client,
            base_url=f"https://{HOST}/",
            host=HOST,
            article_paths={
                "xwdt": "index/xwdt.htm",
                "tzgg": "index/tzgg.htm",
                "tshd": "index/tshd.htm",
                "kydt": "kxky/kydt.htm",
                "dthd": "dtjs/dthd.htm",
                "szgk": "szdw/szgk.htm",
                "jgsz": "xygk/jgsz.htm",
            },
            article_row_parser=_row_with_date,
            people_paths={"zrjs": "szdw/zrjs.htm"},
            people_row_parser=people_em_name,
            content_paths={
                "xyjj": "xygk/xyjj.htm",
                "xrld": "xygk/xrld.htm",
            },
        )

    def _resolve_title(self, soup: BeautifulSoup, body: Tag) -> str | None:
        # 文章标题下方的 h3 是元数据,直接定位标题可避免将日期当成标题。
        title_node = soup.select_one(".tr-title > h1") or soup.select_one(".current a.cur")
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
