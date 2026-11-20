"""使用公开网页模板的精简片段验证mks适配。"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import httpx
import pytest

from gduf_web_api import GdufClient
from gduf_web_api.adapters.mkszyxy import MkszyxyAdapter
from gduf_web_api.errors import InvalidPageError

BASE = "https://mks.gduf.edu.cn"

# 保留官网列表、正文、教师目录和静态栏目各自的 DOM 结构。
PAGES = {
    "/xwzx/xydt.htm": """
        <li><a href="../index.htm">导航</a></li>
        <li id="line_u6_0"><span>2026-11-19</span>
          <a href="https://www.gduf.edu.cn/info/1039/15135.htm">
            马克思主义学院党委理论学习中心组开展学习研讨</a></li>
        <li id="line_u6_1"><span>2026-10-20</span>
          <a href="../info/1121/2048.htm">
            形势与政策虚拟教研室联合省外高校开展云端集体备课会</a></li>
        <span>共254条&nbsp;&nbsp;1/26</span>
    """,
    "/xwzx/xydt/25.htm": """
        <li id="line_u6_0"><span>2026-11-05</span>
          <a href="https://www.gduf.edu.cn/info/1039/15073.htm">
            马克思主义学院举办“结构化研讨教学法赋能思政课堂”教学沙龙</a></li>
        <span>共254条&nbsp;&nbsp;2/26</span>
    """,
    "/info/1121/2048.htm": """
        <div class="art-tit cont-tit"><h3>形势与政策虚拟教研室联合省外高校开展云端集体备课会</h3>
          <p><span>信息来源&#65306;学院办公室</span><span>发布日期&#65306;2026-10-20</span>
          <span>点击量&#65306;<script>loadCounter()</script></span></p></div>
        <div id="vsb_content_501"><p>正文内容</p>
          <img src="../../images/seminar.jpg" style="width:100%" onload="load()">
          <script>loadCounter()</script>
        </div>
        <a href="../../system/resource/download.jsp?id=42">附件</a>

    """,
    "/szll1/js.htm": """
        <li id="line_u6_0"><span>2026-05-11</span><a href="../info/1165/1635.htm">邹国振</a></li>
        <span>共1条&nbsp;&nbsp;1/1</span>
    """,
    "/szll1/szgk.htm": """
        <h2>师资概况</h2>
        <div id="vsb_content_501_u61"><p>学院现有教职工77人</p></div>
    """,
}


@pytest.fixture
def adapter() -> Iterator[MkszyxyAdapter]:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        if str(request.url) == "https://www.gduf.edu.cn/info/1039/15135.htm":
            return httpx.Response(
                200,
                text='<h2>学校主站转载</h2><div id="vsb_content"><p>主站正文</p></div>',
            )
        assert str(request.url) == BASE + request.url.path
        return httpx.Response(200, text=PAGES[request.url.path])

    with GdufClient(transport=httpx.MockTransport(handle), retries=0) as client:
        yield MkszyxyAdapter(client)


def test_articles_and_pagination(adapter: MkszyxyAdapter) -> None:
    first = adapter.get_articles("xydt")
    assert (first.page, first.total_pages, first.total_items) == (1, 26, 254)
    assert len(first.items) == 2
    assert first.items[-1].title == "形势与政策虚拟教研室联合省外高校开展云端集体备课会"
    assert first.items[-1].published_at == date.fromisoformat("2026-10-20")
    assert first.items[-1].category == "xydt"
    assert first.items[-1].url == f"{BASE}/info/1121/2048.htm"

    second = adapter.get_articles("xydt", page=2)
    assert second.page == 2
    assert second.source_url == f"{BASE}/xwzx/xydt/25.htm"
    assert second.items[0].url == "https://www.gduf.edu.cn/info/1039/15073.htm"
    with pytest.raises(InvalidPageError):
        adapter.get_articles("xydt", page=27)


def test_article_detail(adapter: MkszyxyAdapter) -> None:
    article = adapter.get_articles("xydt").items[-1]
    detail = adapter.get_detail(article)
    assert (detail.source, detail.kind) == ("mkszyxy", "article")
    assert detail.title == article.title
    assert detail.published_at == article.published_at
    assert detail.attribution == "学院办公室"
    assert detail.content_text == "正文内容"
    assert detail.images == (f"{BASE}/images/seminar.jpg",)
    assert detail.attachments == (f"{BASE}/system/resource/download.jsp?id=42",)
    assert "<script" not in detail.content_html
    assert "onload=" not in detail.content_html


def test_teacher_and_static_content(adapter: MkszyxyAdapter) -> None:
    teacher = adapter.get_people("js").items[0]
    assert teacher.name == "邹国振"
    assert teacher.url == f"{BASE}/info/1165/1635.htm"

    detail = adapter.get_content("szgk")
    assert (detail.title, detail.content_text) == ("师资概况", "学院现有教职工77人")
    assert (detail.source, detail.kind, detail.category) == ("mkszyxy", "static", "szgk")


def test_school_repost_uses_main_site_and_rejects_unrelated_hosts(adapter: MkszyxyAdapter) -> None:
    article = adapter.get_articles("xydt").items[0]
    assert article.url == "https://www.gduf.edu.cn/info/1039/15135.htm"
    assert adapter.get_detail(article).content_text == "主站正文"
    with pytest.raises(ValueError, match=r"must belong to mks\.gduf\.edu\.cn"):
        adapter.get_detail("https://other.invalid/info/1039/15135.htm")
