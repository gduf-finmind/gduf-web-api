"""广东金融学院继续教育学院官网适配。"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from gduf_web_api.adapters.vsb import MainArtVsbAdapter, row_kjx

if TYPE_CHECKING:
    from bs4 import BeautifulSoup, Tag

    from gduf_web_api.client import GdufClient
    from gduf_web_api.models import ArticleSummary


def _parse_article(row: Tag, page_url: str, category: str | None) -> ArticleSummary | None:
    """复用日期在前的 VSB 列表解析。并保留继续教育学院来源标识。"""
    item = row_kjx(row, page_url, category)
    return replace(item, source=JjxyAdapter.code) if item else None


class JjxyAdapter(MainArtVsbAdapter):
    """读取继续教育学院的招生、培训、教学、学籍和其他公开栏目。"""

    code = "jjxy"
    article_row_selector = ".main_conRCb li[id^='line_']"

    def __init__(self, client: GdufClient) -> None:
        """绑定现行 HTTPS 域名。为教学和学籍的同名公告使用独立栏目键。"""
        super().__init__(
            client,
            base_url="https://jxjy.gduf.edu.cn/",
            host="jxjy.gduf.edu.cn",
            article_paths={
                "zsjz": "zszl/zsjz.htm",
                "pxdt": "pxzl/pxdt.htm",
                "jxgl_tzgg": "jxgl/tzgg.htm",
                "jwgl": "jxgl/jwgl.htm",
                "kwgl": "jxgl/kwgl.htm",
                "xmsb": "jxgl/xmsb.htm",
                "xjgl_tzgg": "xjgl/tzgg.htm",
                "xwgl": "xjgl/xwgl.htm",
                "xgdw": "xsgl/xgdw.htm",
                "xszz": "xsgl/xszz.htm",
                "xsfc": "xsgl/xsfc.htm",
                "dyhd": "djgz/dyhd.htm",
                "lxyz": "djgz/lxyz.htm",
                "zbjs": "djgz/zbjs.htm",
                "fwzn": "gzlc/fwzn.htm",
                "xgxz": "gzlc/xgxz.htm",
            },
            article_row_parser=_parse_article,
            content_paths={
                "xygk": "xygk/xygk.htm",
                "xyld": "xygk/xyld.htm",
                "jgsz": "xygk/jgsz.htm",
                "lxfs": "xygk/lxfs.htm",
            },
        )

    def _fetch(self, url: str) -> tuple[BeautifulSoup, str]:
        """按官网归档页脚本窗口保留当前页。避免相邻页文章重复。"""
        soup, page_url = super()._fetch(url)
        if any("_vsb_showNewsStaticList(" in str(script.string) for script in soup("script")):
            rows = soup.select(self.article_row_selector)
            # 官网 statlist.js 每页 16 条。尾页余数决定归档窗口的起点。
            page_size = 16
            total, _, _ = self._pagination(soup, len(rows))
            start = -total % page_size
            for row in rows[:start] + rows[start + page_size :]:
                row.decompose()
        return soup, page_url
