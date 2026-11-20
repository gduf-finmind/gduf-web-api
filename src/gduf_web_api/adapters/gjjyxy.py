"""广东金融学院国际教育学院官网适配。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from gduf_web_api.adapters.vsb import (
    VsbAdapter,
    _absolute,
    _clean_text,
    _download_attachments,
    _parse_date,
)
from gduf_web_api.models import ArticleSummary

if TYPE_CHECKING:
    from datetime import date

    from bs4 import BeautifulSoup, Tag

    from gduf_web_api.client import GdufClient


def _parse_article(row: Tag, page_url: str, category: str | None) -> ArticleSummary | None:
    """将图文卡片或文字行转换为文章摘要。按当前列表页解析相对链接。"""
    anchor = row.select_one("a[href]")
    if anchor is None:
        return None
    url = _absolute(page_url, str(anchor["href"]))
    heading = anchor.select_one("h5, font")
    title = _clean_text(str(anchor.get("title") or (heading.get_text() if heading else "")))
    if not url or not title:
        return None
    date_node = anchor.select_one(".date, span")
    summary = anchor.select_one(".con p")
    image = anchor.select_one("img[src]")
    return ArticleSummary(
        title=title,
        url=url,
        published_at=_parse_date(date_node.get_text(strip=True) if date_node else None),
        summary=_clean_text(summary.get_text(" ", strip=True)) if summary else None,
        image_url=_absolute(page_url, str(image["src"])) if image else None,
        category=category,
        source=GjjyxyAdapter.code,
    )


class GjjyxyAdapter(VsbAdapter):
    """读取国际教育学院的新闻、栏目文章以及静态页面。"""

    code = "gjjyxy"
    article_row_selector = "ul.list_box_news > li, ul.list_box_news1 > li"

    def __init__(self, client: GdufClient) -> None:
        """绑定现行 HTTPS 域名。并按栏目类型配置页面路径。"""
        super().__init__(
            client,
            base_url="https://gjjy.gduf.edu.cn/",
            host="gjjy.gduf.edu.cn",
            article_paths={
                "xyxw": "xygk/xyxw.htm",
                "tzgg": "tzgg.htm",
                "xxzl": "djwh/xxzl.htm",
                "djdt": "djwh/djdt.htm",
                "jytd": "szdw/jytd.htm",
                "zyjs": "szdw/zyjs.htm",
                "jxjw": "jxky/jxjw.htm",
                "xshd": "jxky/xshd.htm",
                "jxkyzd": "jxky/jxkyzd.htm",
                "bkping_gu": "jxky/bkping_gu.htm",
                "xssw_xshd": "xssw/xshd.htm",
                "xzfc": "xssw/xzfc.htm",
                "xsglzd": "xssw/xsglzd.htm",
                "bszn": "xssw/bszn.htm",
            },
            article_row_parser=_parse_article,
            content_paths={
                "xyjj": "xygk/xyjj.htm",
                "xrld": "xygk/xrld.htm",
                "jgsz": "xygk/jgsz.htm",
                "lxfs": "xygk/lxfs.htm",
                "szgk": "szdw/szgk.htm",
                "xgtd": "szdw/xgtd.htm",
                "xztd": "szdw/xztd.htm",
            },
        )

    def _fetch(self, url: str) -> tuple[BeautifulSoup, str]:
        """在 VSB 归档页去掉相邻页的列表行。再交给通用列表解析。"""
        soup, page_url = super()._fetch(url)
        if any("_vsb_showNewsStaticList(" in str(script.string) for script in soup("script")):
            rows = soup.select(self.article_row_selector)
            page_size = 6 if soup.select_one("ul.list_box_news1") else 15
            total, _, _ = self._pagination(soup, len(rows))
            start = -total % page_size
            for row in rows[:start] + rows[start + page_size :]:
                row.decompose()
        return soup, page_url

    def _find_body(self, soup: BeautifulSoup) -> Tag | None:
        """定位文章和静态页的正文 div。避开同前缀的空统计 span。"""
        return soup.select_one(
            ".ar_article[id^='vsb_content'], "
            ".ar_article div[id^='vsb_content'] > div[id^='vsb_content']"
        ) or super()._find_body(soup)

    def _parse_meta(
        self, soup: BeautifulSoup, page_url: str
    ) -> tuple[date | None, str | None, int | None, str | None, str | None]:
        """从标题区提取日期。并解析正文附近的上一篇和下一篇链接。"""
        time = soup.select_one(".ar_article_box .nav01 h6")
        previous = soup.select_one(".highlight.prev a[href]")
        following = soup.select_one(".highlight.next a[href]")
        return (
            _parse_date(time.get_text(" ", strip=True) if time else None),
            None,
            None,
            _absolute(page_url, str(previous["href"])) if previous else None,
            _absolute(page_url, str(following["href"])) if following else None,
        )

    def _extra_attachments(self, soup: BeautifulSoup, page_url: str) -> tuple[str, ...]:
        """收集 VSB 的无文件扩展名附件下载链接。"""
        return _download_attachments(soup, page_url)
