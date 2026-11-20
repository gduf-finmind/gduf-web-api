"""适配马克思主义学院官网(mks.gduf.edu.cn)。"""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from gduf_web_api.adapters.main_site import HOST as MAIN_HOST
from gduf_web_api.adapters.vsb import (
    VsbAdapter,
    _clean_text,
    _download_attachments,
    _parse_date,
    people_em_name,
    row_date_first,
)

if TYPE_CHECKING:
    from datetime import date

    from bs4 import BeautifulSoup

    from gduf_web_api.client import GdufClient
    from gduf_web_api.models import ArticleSummary, ContentDetail, PersonSummary

HOST = "mks.gduf.edu.cn"


class MkszyxyAdapter(VsbAdapter):
    """读取马克思主义学院的文章栏目、教师目录和静态正文。"""

    code = "mkszyxy"

    def __init__(self, client: GdufClient) -> None:
        super().__init__(
            client,
            base_url=f"https://{HOST}/",
            host=HOST,
            article_paths={
                "xydt": "xwzx/xydt.htm",
                "jxdt": "jyjx/jxdt.htm",
                "xsdt": "kxyj/xsdt.htm",
                "djgz": "djgh/djgz.htm",
            },
            article_row_parser=row_date_first,
            people_paths={
                "js": "szll1/js.htm",
                "fjs": "szll1/fjs.htm",
                "jsjqt": "szll1/jsjqt.htm",
            },
            people_row_parser=people_em_name,
            content_paths={
                "xyjj": "xygk/xyjj.htm",
                "gltd": "xygk/gltd.htm",
                "jgsz": "xygk/jgsz.htm",
                "szgk": "szll1/szgk.htm",
            },
        )

    def get_detail(self, item_or_url: ArticleSummary | PersonSummary | str) -> ContentDetail:
        """委托主站适配器解析转载。学院详情沿用原有的同域校验。"""
        url = item_or_url if isinstance(item_or_url, str) else item_or_url.url
        if urlsplit(url).hostname == MAIN_HOST:
            return self._client.get_detail(item_or_url, source="main")
        return super().get_detail(item_or_url)

    def _parse_meta(
        self, soup: BeautifulSoup, page_url: str
    ) -> tuple[date | None, str | None, int | None, str | None, str | None]:
        # 来源和日期分别位于元数据行的两个 span,点击量由脚本加载。
        fields = {}
        for node in soup.select(".art-tit > p > span"):
            label, _, value = node.get_text(" ", strip=True).partition("\uff1a")
            fields[label] = value
        return (
            _parse_date(fields.get("发布日期")),
            _clean_text(fields.get("信息来源")),
            None,
            None,
            None,
        )

    def _extra_attachments(self, soup: BeautifulSoup, page_url: str) -> tuple[str, ...]:
        # 下载链接可能没有扩展名,按 VSB 下载入口补充附件。
        return _download_attachments(soup, page_url)
