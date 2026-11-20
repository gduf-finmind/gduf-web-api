"""使用公开网页模板的精简片段验证flx适配。"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import httpx
import pytest

from gduf_web_api import GdufClient
from gduf_web_api.adapters.fx import FxAdapter

BASE = "https://flx.gduf.edu.cn"

# 保留官网列表、正文、教师目录和静态栏目各自的 DOM 结构。
PAGES = {
    "/tzgg/xwzx.htm": """
        <li><a href="../index.htm">导航</a></li>
        <li id="line_u6_0">
          <a href="../info/1071/3536.htm">
            <em>法学院举办法律硕士研究生期中座谈会</em><span>2026-11-12</span></a></li>
        <span>共409条&nbsp;&nbsp;1/35</span>
    """,
    "/tzgg/xwzx/34.htm": """
        <li id="line_u6_0">
          <a href="../../info/1071/3532.htm">
            <em>师者座谈领航&#65292;学子微课开讲</em><span>2026-11-12</span></a></li>
        <span>共409条&nbsp;&nbsp;2/35</span>
    """,
    "/info/1071/3536.htm": """
        <div class="tr-title"><h1>法学院举办法律硕士研究生期中座谈会</h1>
          <h3>作者&#65306;<span>学院办公室</span>时间&#65306;2026-11-12<span></span>点击数&#65306;</h3></div>
        <div id="vsb_content"><p>正文内容</p>
          <img src="../../images/meeting.jpg" style="width:100%" onload="load()">
          <script>loadCounter()</script>
        </div>
        <a href="../../system/resource/download.jsp?id=42">附件</a>
        <div class="tr-bom"><h5>下一篇&#65306;<a href="3532.htm">后续报道</a></h5></div>
    """,
    "/szdw/jsml.htm": """
        <li id="line_u6_0">
          <a href="../info/1164/3039.htm">
            <em>张雅萍</em><span>2026-05-11</span></a></li>
        <span>共1条&nbsp;&nbsp;1/1</span>
    """,
    "/xygk/xyjj.htm": """
        <h2>广东金融学院法学院简介</h2>
        <div id="vsb_content_501_u61"><p>法学院师资力量雄厚</p></div>
    """,
}


@pytest.fixture
def adapter() -> Iterator[FxAdapter]:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert str(request.url) == BASE + request.url.path
        return httpx.Response(200, text=PAGES[request.url.path])

    with GdufClient(transport=httpx.MockTransport(handle), retries=0) as client:
        yield FxAdapter(client)


def test_articles_and_pagination(adapter: FxAdapter) -> None:
    first = adapter.get_articles("xwzx")
    assert (first.page, first.total_pages, first.total_items) == (1, 35, 409)
    assert len(first.items) == 1
    assert first.items[-1].title == "法学院举办法律硕士研究生期中座谈会"
    assert first.items[-1].published_at == date.fromisoformat("2026-11-12")
    assert first.items[-1].category == "xwzx"
    assert first.items[-1].url == f"{BASE}/info/1071/3536.htm"

    second = adapter.get_articles("xwzx", page=2)
    assert second.page == 2
    assert second.source_url == f"{BASE}/tzgg/xwzx/34.htm"
    assert second.items[0].url == f"{BASE}/info/1071/3532.htm"


def test_article_detail(adapter: FxAdapter) -> None:
    article = adapter.get_articles("xwzx").items[-1]
    detail = adapter.get_detail(article)
    assert (detail.source, detail.kind) == ("fx", "article")
    assert detail.title == article.title
    assert detail.published_at == article.published_at
    assert detail.attribution == "学院办公室"
    assert detail.content_text == "正文内容"
    assert detail.images == (f"{BASE}/images/meeting.jpg",)
    assert detail.attachments == (f"{BASE}/system/resource/download.jsp?id=42",)
    assert "<script" not in detail.content_html
    assert "onload=" not in detail.content_html
    assert detail.next_url == f"{BASE}/info/1071/3532.htm"


def test_teacher_and_static_content(adapter: FxAdapter) -> None:
    teacher = adapter.get_people("jsml").items[0]
    assert teacher.name == "张雅萍"
    assert teacher.url == f"{BASE}/info/1164/3039.htm"

    detail = adapter.get_content("xyjj")
    assert (detail.title, detail.content_text) == ("广东金融学院法学院简介", "法学院师资力量雄厚")
    assert (detail.source, detail.kind, detail.category) == ("fx", "static", "xyjj")
