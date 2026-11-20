"""使用公开网页模板的精简片段验证gggl适配。"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import httpx
import pytest

from gduf_web_api import GdufClient
from gduf_web_api.adapters.ggglxy import GgglxyAdapter

BASE = "https://gggl.gduf.edu.cn"

# 保留官网列表、正文、教师目录和静态栏目各自的 DOM 结构。
PAGES = {
    "/index/xwdt.htm": """
        <li><a href="../index.htm">导航</a></li>
        <li id="line_u6_0">
          <a href="../info/1121/3801.htm"
             title="何亦名院长参加第八届华南地区 MPA 教育发展研讨会并作专题演讲">
            <em>截断标题...</em>
            <div class="date">2026-11-19</div></a></li>
        <span>共291条&nbsp;&nbsp;1/25</span>
    """,
    "/index/xwdt/24.htm": """
        <li id="line_u6_0">
          <a href="../../info/1121/3763.htm"
             title="华南农业大学贾海薇教授做客公共管理双周论坛">
            <em>截断标题...</em>
            <div class="date">2026-10-19</div></a></li>
        <span>共291条&nbsp;&nbsp;2/25</span>
    """,
    "/info/1121/3801.htm": """
        <div class="tr-title"><h1>何亦名院长参加第八届华南地区 MPA 教育发展研讨会并作专题演讲</h1>
          <h3>作者&#65306;<span>学院办公室</span>时间&#65306;2026-11-19<span></span>点击数&#65306;</h3></div>
        <div id="vsb_content"><p>正文内容</p>
          <img src="../../images/forum.jpg" style="width:100%" onload="load()">
          <script>loadCounter()</script>
        </div>
        <a href="../../system/resource/download.jsp?id=42">附件</a>
        <div class="tr-bom"><h5>下一篇&#65306;<a href="3769.htm">后续报道</a></h5></div>
    """,
    "/szdw/zrjs.htm": """
        <li id="line_u6_0">
          <a href="../info/1134/3740.htm"
             title="何亦名">
            <em>何亦名</em>
            <div class="date">2026-05-11</div></a></li>
        <span>共1条&nbsp;&nbsp;1/1</span>
    """,
    "/xygk/xyjj.htm": """
        <div class="current"><h2><a class="cur" href="xyjj.htm">学院简介</a></h2></div>
        <h2>学院概况</h2>
        <div id="vsb_content_501_u61"><p>公共管理学院</p></div>
    """,
}


@pytest.fixture
def adapter() -> Iterator[GgglxyAdapter]:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert str(request.url) == BASE + request.url.path
        return httpx.Response(200, text=PAGES[request.url.path])

    with GdufClient(transport=httpx.MockTransport(handle), retries=0) as client:
        yield GgglxyAdapter(client)


def test_articles_and_pagination(adapter: GgglxyAdapter) -> None:
    first = adapter.get_articles("xwdt")
    assert (first.page, first.total_pages, first.total_items) == (1, 25, 291)
    assert len(first.items) == 1
    assert first.items[-1].title == "何亦名院长参加第八届华南地区 MPA 教育发展研讨会并作专题演讲"
    assert first.items[-1].published_at == date.fromisoformat("2026-11-19")
    assert first.items[-1].category == "xwdt"
    assert first.items[-1].url == f"{BASE}/info/1121/3801.htm"

    second = adapter.get_articles("xwdt", page=2)
    assert second.page == 2
    assert second.source_url == f"{BASE}/index/xwdt/24.htm"
    assert second.items[0].url == f"{BASE}/info/1121/3763.htm"


def test_article_detail(adapter: GgglxyAdapter) -> None:
    article = adapter.get_articles("xwdt").items[-1]
    detail = adapter.get_detail(article)
    assert (detail.source, detail.kind) == ("ggglxy", "article")
    assert detail.title == article.title
    assert detail.published_at == article.published_at
    assert detail.attribution == "学院办公室"
    assert detail.content_text == "正文内容"
    assert detail.images == (f"{BASE}/images/forum.jpg",)
    assert detail.attachments == (f"{BASE}/system/resource/download.jsp?id=42",)
    assert "<script" not in detail.content_html
    assert "onload=" not in detail.content_html
    assert detail.next_url == f"{BASE}/info/1121/3769.htm"


def test_teacher_and_static_content(adapter: GgglxyAdapter) -> None:
    teacher = adapter.get_people("zrjs").items[0]
    assert teacher.name == "何亦名"
    assert teacher.url == f"{BASE}/info/1134/3740.htm"

    detail = adapter.get_content("xyjj")
    assert (detail.title, detail.content_text) == ("学院简介", "公共管理学院")
    assert (detail.source, detail.kind, detail.category) == ("ggglxy", "static", "xyjj")
