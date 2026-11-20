from datetime import date

import httpx
import pytest

from gduf_web_api import GdufClient, InvalidPageError
from gduf_web_api.adapters.jjxy import JjxyAdapter


def test_teaching_archive_excludes_adjacent_pages() -> None:
    """第二页包含 31 行原始 HTML。归档窗口只应返回中间 16 行。"""
    rows = "".join(
        f'<li id="line_u8_{index}" style="display:none;">'
        f'<a href="../../info/1072/{index}.htm"><span>2025-01-09</span>'
        f"<em>教学通知 {index}</em></a></li>"
        for index in range(31)
    )
    paths: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "jxjy.gduf.edu.cn"
        assert request.url.scheme == "https"
        paths.append(request.url.path)
        if request.url.path == "/jxgl/tzgg.htm":
            return httpx.Response(200, text="<td>共41条&nbsp;&nbsp;1/3</td>")
        assert request.url.path == "/jxgl/tzgg/2.htm"
        return httpx.Response(
            200,
            text=f"""
            <div class="main_conRCb"><ul>{rows}</ul><td>共41条&nbsp;&nbsp;2/3</td></div>
            <script>_vsb_showNewsStaticList("u8", 31, 5, pageCount,rowCount)</script>
        """,
        )

    with GdufClient(transport=httpx.MockTransport(respond)) as client:
        adapter = JjxyAdapter(client)
        result = adapter.get_articles("jxgl_tzgg", page=2)
        with pytest.raises(InvalidPageError):
            adapter.get_articles("jxgl_tzgg", page=4)

    assert paths == ["/jxgl/tzgg.htm", "/jxgl/tzgg/2.htm"]
    assert (result.page, result.total_pages, result.total_items) == (2, 3, 41)
    assert len(result.items) == 16
    assert result.items[0].title == "教学通知 7"
    assert result.items[-1].title == "教学通知 22"
    assert result.items[0].url == "https://jxjy.gduf.edu.cn/info/1072/7.htm"
    assert result.items[0].published_at == date(2025, 1, 9)
    assert all(item.source == "jjxy" and item.category == "jxgl_tzgg" for item in result.items)


def test_enrollment_detail_attachment_and_static_content() -> None:
    """招生简章以列表摘要进入详情。并保留正文中的 PDF 链接。"""
    title = "广东金融学院高等学历继续教育2026年招生简章"
    pages = {
        "/zszl/zsjz.htm": f"""
            <div class="main_conRCb"><ul><li id="line_u8_0">
            <a href="../info/1063/3215.htm"><span>2026-08-10</span><em>{title}</em></a>
            </li></ul></div>
        """,
        "/info/1063/3215.htm": f"""
            <div class="main_contit"><h2>{title}</h2>
            <p>作者&#65306; 时间&#65306;2026-08-10 点击数&#65306;</p></div>
            <div class="main_conDiv" id="vsb_content">
            <p>请查阅<a href="../../__local/enrollment.pdf">招生简章附件</a>。</p></div>
            <ul class="main_art"><li>下一篇&#65306;<a href="3213.htm">ACCA招生简章</a></li></ul>
        """,
        "/xygk/xygk.htm": """
            <h2>广东金融学院继续教育学院简介</h2>
            <div id="vsb_content_501_1650_u81"><div id="vsb_content_501">
            <p>负责成人高等教育、继续教育和在职人员培训。</p></div>
            <span id="vsb_content_501_1650_u8"></span></div>
        """,
        "/xjgl/tzgg.htm": """
            <div class="main_conRCb"><ul><li id="line_u8_0">
            <a href="../info/1077/3189.htm"><span>2026-05-14</span><em>毕业证书发放</em></a>
            </li></ul></div>
        """,
    }
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=pages[req.url.path]))
    with GdufClient(transport=transport) as client:
        adapter = JjxyAdapter(client)
        summary = adapter.get_articles("zsjz").items[0]
        detail = adapter.get_detail(summary)
        overview = adapter.get_content("xygk")
        school_roll_notice = adapter.get_articles("xjgl_tzgg").items[0]

    assert detail.source == overview.source == summary.source == "jjxy"
    assert detail.title == summary.title == title
    assert detail.published_at == summary.published_at == date(2026, 8, 10)
    assert "招生简章附件" in detail.content_text
    assert detail.attachments == ("https://jxjy.gduf.edu.cn/__local/enrollment.pdf",)
    assert detail.next_url == "https://jxjy.gduf.edu.cn/info/1063/3213.htm"
    assert overview.kind == "static"
    assert overview.content_text == "负责成人高等教育、继续教育和在职人员培训。"
    assert school_roll_notice.url == "https://jxjy.gduf.edu.cn/info/1077/3189.htm"
