from datetime import date

import httpx

from gduf_web_api import GdufClient
from gduf_web_api.adapters.gjjyxy import GjjyxyAdapter


def test_news_cards_archive_and_detail() -> None:
    """覆盖官网图文卡片、归档页重叠行和新闻正文的完整读取路径。"""
    title = "广东金融学院来华留学生醒狮非遗体验活动"
    card = """
        <li><a href="../../info/1063/2190.htm" title="广东金融学院来华留学生醒狮非遗体验活动">
            <img src="/__local/lion.jpg"><div class="con">
            <h5>截断标题…</h5><p>看醒狮起舞。学南狮功夫。</p>
            <div class="date">2026-11-18</div></div></a></li>
    """
    archive_rows = "".join(
        f'<li><a href="../../info/1063/{number}.htm"><h5>新闻 {number}</h5></a></li>'
        for number in range(11)
    )
    pages = {
        "/xygk/xyxw.htm": f"""
            <nav><ul><li><a href="/index.htm">首页</a></li></ul></nav>
            <ul class="list_box_news1">{card.replace("../../info/", "../info/")}</ul>
            <td id="fanye1072315">共358条&nbsp;&nbsp;1/60</td>
        """,
        "/xygk/xyxw/59.htm": f"""
            <ul class="list_box_news1">{archive_rows}</ul>
            <td id="fanye1072315">共358条&nbsp;&nbsp;2/60</td>
            <script>_vsb_showNewsStaticList("u15", 11, 5, pageCount,rowCount)</script>
        """,
        "/info/1063/2190.htm": f"""
            <div class="ar_article_box"><div class="nav01"><h3>{title}</h3>
            <h6><span><strong>时间&#65306;</strong>2026-11-18</span></h6></div>
            <div id="vsb_content_4" class="ar_article">
                <p>来华留学生体验醒狮非遗。</p><img src="../../__local/lion.jpg">
            </div></div>
            <h1 class="highlight next"><a href="2187.htm">下一篇</a></h1>
        """,
    }

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.scheme == "https"
        assert request.url.host == "gjjy.gduf.edu.cn"
        return httpx.Response(200, text=pages[request.url.path])

    with GdufClient(transport=httpx.MockTransport(respond)) as client:
        adapter = GjjyxyAdapter(client)
        current = adapter.get_articles("xyxw")
        archived = adapter.get_articles("xyxw", page=2)
        detail = adapter.get_detail(current.items[0])

    assert len(current.items) == 1
    assert current.items[0].title == title
    assert current.items[0].source == detail.source == "gjjyxy"
    assert current.items[0].summary == "看醒狮起舞。学南狮功夫。"
    assert current.items[0].image_url == "https://gjjy.gduf.edu.cn/__local/lion.jpg"
    assert (archived.page, archived.total_pages, archived.total_items) == (2, 60, 358)
    assert [item.title for item in archived.items] == [
        "新闻 2",
        "新闻 3",
        "新闻 4",
        "新闻 5",
        "新闻 6",
        "新闻 7",
    ]
    assert detail.title == title
    assert detail.content_text == "来华留学生体验醒狮非遗。"
    assert detail.published_at == current.items[0].published_at == date(2026, 11, 18)
    assert detail.images == ("https://gjjy.gduf.edu.cn/__local/lion.jpg",)
    assert detail.next_url == "https://gjjy.gduf.edu.cn/info/1063/2187.htm"


def test_notice_and_static_content() -> None:
    """验证文字公告和只有图片正文的静态页。"""
    pages = {
        "/tzgg.htm": """
            <ul class="list_box_news"><li><a href="info/1044/2100.htm">
            <font>新生群声明</font><span>2026-07-29</span></a></li></ul>
        """,
        "/xygk/jgsz.htm": """
            <div class="ar_article_box"><div class="nav01"><h3>国际教育学院机构设置</h3></div>
            <div class="ar_article"><div id="vsb_content_4_1414_u151">
                <div id="vsb_content_4"><img src="/__local/structure.png"></div>
                <span id="vsb_content_4_1414_u15"></span>
            </div></div></div>
        """,
    }
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=pages[req.url.path]))
    with GdufClient(transport=transport) as client:
        adapter = GjjyxyAdapter(client)
        notice = adapter.get_articles("tzgg").items[0]
        content = adapter.get_content("jgsz")

    assert notice.title == "新生群声明"
    assert notice.url == "https://gjjy.gduf.edu.cn/info/1044/2100.htm"
    assert notice.published_at == date(2026, 7, 29)
    assert content.title == "国际教育学院机构设置"
    assert content.kind == "static"
    assert content.images == ("https://gjjy.gduf.edu.cn/__local/structure.png",)
