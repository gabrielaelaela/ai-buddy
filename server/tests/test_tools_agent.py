
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from src.agent import tools


# ---------------------------------------------------------------------
# Вспомогательные классы
# ---------------------------------------------------------------------

class FakeResponse:
    def __init__(self, text="", content=None, status_error=None):
        self.text = text
        self.content = content if content is not None else text.encode()
        self.status_error = status_error

    def raise_for_status(self):
        if self.status_error:
            raise self.status_error


class FakeHTTPClient:
    def __init__(self, responses):
        self.responses = responses
        self.requested_urls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    async def get(self, url):
        self.requested_urls.append(str(url))
        response = self.responses.get(str(url))

        if isinstance(response, Exception):
            raise response

        if response is None:
            raise AssertionError(f"Unexpected URL: {url}")

        return response


class FakeSessionContext:
    def __init__(self, session=None):
        self.session = session or object()

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, *args):
        pass


def make_user(
    name="Иван",
    position="Разработчик",
    department="IT",
    team="Backend",
    buddy_id=None,
    lead_id=None,
):
    return SimpleNamespace(
        name=name,
        position=position,
        department=department,
        team=team,
        buddy_id=buddy_id,
        lead_id=lead_id,
    )


# ---------------------------------------------------------------------
# fetch_habr_listing
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_fetch_habr_listing_parses_articles(monkeypatch):
    html = """
    <article class="tm-articles-list__item" id="article_123">
        <a class="tm-title__link" href="/ru/articles/123/">
            Тестовая статья
        </a>
        <a class="tm-user-info__username">Автор</a>
        <time datetime="2026-01-01"></time>
        <div class="tm-publication-hubs">
            <a>Python</a>
            <a>Backend</a>
        </div>
    </article>
    """

    monkeypatch.setattr(tools, "HABR_LISTING_PAGES", 1)

    client = FakeHTTPClient({
        f"{tools.HABR_COMPANY_URL}page1/": FakeResponse(html)
    })

    result = await tools.fetch_habr_listing(client)

    assert len(result) == 1

    article = result[0]
    assert article["id"] == "article_123"
    assert article["title"] == "Тестовая статья"
    assert article["url"] == "https://habr.com/ru/articles/123/"
    assert article["author"] == "Автор"
    assert article["published_at"] == "2026-01-01"
    assert article["categories"] == ["Python", "Backend"]


@pytest.mark.asyncio
async def test_fetch_habr_listing_skips_articles_without_title_link(
    monkeypatch,
):
    html = """
    <article class="tm-articles-list__item">
        <span>Статья без ссылки</span>
    </article>
    """

    monkeypatch.setattr(tools, "HABR_LISTING_PAGES", 1)

    client = FakeHTTPClient({
        f"{tools.HABR_COMPANY_URL}page1/": FakeResponse(html)
    })

    result = await tools.fetch_habr_listing(client)

    assert result == []


@pytest.mark.asyncio
async def test_fetch_habr_listing_skips_articles_without_href(
    monkeypatch,
):
    html = """
    <article class="tm-articles-list__item">
        <a class="tm-title__link">Статья без URL</a>
    </article>
    """

    monkeypatch.setattr(tools, "HABR_LISTING_PAGES", 1)

    client = FakeHTTPClient({
        f"{tools.HABR_COMPANY_URL}page1/": FakeResponse(html)
    })

    result = await tools.fetch_habr_listing(client)

    assert result == []


@pytest.mark.asyncio
async def test_fetch_habr_listing_handles_http_error(monkeypatch):
    monkeypatch.setattr(tools, "HABR_LISTING_PAGES", 1)

    client = FakeHTTPClient({
        f"{tools.HABR_COMPANY_URL}page1/": httpx.ConnectError(
            "Connection failed"
        )
    })

    result = await tools.fetch_habr_listing(client)

    assert result == []


@pytest.mark.asyncio
async def test_fetch_habr_listing_fetches_multiple_pages(monkeypatch):
    monkeypatch.setattr(tools, "HABR_LISTING_PAGES", 2)

    client = FakeHTTPClient({
        f"{tools.HABR_COMPANY_URL}page1/": FakeResponse(""),
        f"{tools.HABR_COMPANY_URL}page2/": FakeResponse(""),
    })

    result = await tools.fetch_habr_listing(client)

    assert result == []
    assert len(client.requested_urls) == 2


# ---------------------------------------------------------------------
# get_my_profile
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_my_profile_user_not_found(monkeypatch):
    get_user_mock = AsyncMock(return_value=None)

    monkeypatch.setattr(
        tools,
        "session_factory",
        lambda: FakeSessionContext(),
    )
    monkeypatch.setattr(
        tools,
        "get_user_by_id",
        get_user_mock,
    )

    result = await tools.get_my_profile(user_id=10)

    assert result == {"error": "Current user not found"}
    get_user_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_my_profile_returns_user_with_buddy_and_lead(
    monkeypatch,
):
    user = make_user(
        buddy_id=2,
        lead_id=3,
    )
    buddy = make_user(name="Бадди")
    lead = make_user(name="Руководитель")

    get_user_mock = AsyncMock(
        side_effect=[user, buddy, lead]
    )

    monkeypatch.setattr(
        tools,
        "session_factory",
        lambda: FakeSessionContext(),
    )
    monkeypatch.setattr(
        tools,
        "get_user_by_id",
        get_user_mock,
    )

    result = await tools.get_my_profile(user_id=1)

    assert result == {
        "name": "Иван",
        "position": "Разработчик",
        "department": "IT",
        "team": "Backend",
        "buddy": "Бадди",
        "lead": "Руководитель",
    }

    assert get_user_mock.await_count == 3


@pytest.mark.asyncio
async def test_get_my_profile_without_buddy_and_lead(monkeypatch):
    user = make_user()

    get_user_mock = AsyncMock(return_value=user)

    monkeypatch.setattr(
        tools,
        "session_factory",
        lambda: FakeSessionContext(),
    )
    monkeypatch.setattr(
        tools,
        "get_user_by_id",
        get_user_mock,
    )

    result = await tools.get_my_profile(user_id=1)

    assert result["buddy"] is None
    assert result["lead"] is None
    assert get_user_mock.await_count == 1


@pytest.mark.asyncio
async def test_get_my_profile_without_buddy(monkeypatch):
    user = make_user(buddy_id=None, lead_id=3)
    lead = make_user(name="Руководитель")

    get_user_mock = AsyncMock(side_effect=[user, lead])

    monkeypatch.setattr(
        tools,
        "session_factory",
        lambda: FakeSessionContext(),
    )
    monkeypatch.setattr(
        tools,
        "get_user_by_id",
        get_user_mock,
    )

    result = await tools.get_my_profile(user_id=1)

    assert result["buddy"] is None
    assert result["lead"] == "Руководитель"


# ---------------------------------------------------------------------
# get_my_checklists
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_my_checklists_returns_checklists(monkeypatch):
    checklists = [
        {"id": 1, "title": "Основы Python"},
        {"id": 2, "title": "Git"},
    ]

    get_checklists_mock = AsyncMock(return_value=checklists)

    monkeypatch.setattr(
        tools,
        "get_user_checklists",
        get_checklists_mock,
    )

    result = await tools.get_my_checklists(user_id=10)

    assert result == {
        "checklists": checklists,
        "deadline_timezone": "Europe/Moscow",
    }

    get_checklists_mock.assert_awaited_once_with(user_id=10)


@pytest.mark.asyncio
async def test_get_my_checklists_returns_empty_list(monkeypatch):
    monkeypatch.setattr(
        tools,
        "get_user_checklists",
        AsyncMock(return_value=[]),
    )

    result = await tools.get_my_checklists(user_id=10)

    assert result["checklists"] == []


# ---------------------------------------------------------------------
# search_habr_articles
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_habr_articles_empty_query():
    result = await tools.search_habr_articles("   ")

    assert result == {"error": "Search query cannot be empty"}


@pytest.mark.asyncio
async def test_search_habr_articles_query_without_searchable_words(monkeypatch):
    fake_client = FakeHTTPClient({
        tools.HABR_RSS_URL: FakeResponse(
            "<rss><channel></channel></rss>"
        )
    })

    monkeypatch.setattr(
        tools.httpx,
        "AsyncClient",
        lambda **kwargs: fake_client,
    )

    listing_mock = AsyncMock()
    monkeypatch.setattr(
        tools,
        "fetch_habr_listing",
        listing_mock,
    )

    result = await tools.search_habr_articles("a б")

    assert result == {
        "query": "a б",
        "articles": [],
        "total_found": 0,
    }

    listing_mock.assert_not_awaited()
    assert fake_client.requested_urls == [tools.HABR_RSS_URL]


@pytest.mark.asyncio
async def test_search_habr_articles_success(monkeypatch):
    article_url = "https://habr.com/ru/articles/12345/"

    rss = """
    <rss>
      <channel>
        <item>
          <title>Python и тестирование</title>
          <guid>https://habr.com/ru/articles/12345/</guid>
          <description><![CDATA[
            <p>Статья о Python</p>
          ]]></description>
          <pubDate>Mon, 01 Jan 2026 10:00:00 GMT</pubDate>
          <category>Python</category>
        </item>
      </channel>
    </rss>
    """

    article_html = """
    <div class="article-formatted-body">
        <p>Текст статьи</p>
        <script>Удалить этот скрипт</script>
        <style>Удалить этот стиль</style>
    </div>
    """

    fake_client = FakeHTTPClient({
        tools.HABR_RSS_URL: FakeResponse(rss),
        article_url: FakeResponse(article_html),
    })

    monkeypatch.setattr(
        tools.httpx,
        "AsyncClient",
        lambda **kwargs: fake_client,
    )
    monkeypatch.setattr(
        tools,
        "fetch_habr_listing",
        AsyncMock(return_value=[]),
    )

    result = await tools.search_habr_articles("Python")

    assert result["query"] == "Python"
    assert result["total_found"] == 1

    article = result["articles"][0]

    assert article["id"] == "habr_12345"
    assert article["title"] == "Python и тестирование"
    assert article["url"] == article_url
    assert "Текст статьи" in article["content"]
    assert "Удалить этот скрипт" not in article["content"]
    assert "Удалить этот стиль" not in article["content"]
    assert article["categories"] == ["Python"]


@pytest.mark.asyncio
async def test_search_habr_articles_uses_listing_when_rss_is_empty(
    monkeypatch,
):
    article_url = "https://habr.com/ru/articles/12345/"

    listing_article = {
        "id": "article_12345",
        "title": "Python разработка",
        "url": article_url,
        "description": "Материал о Python",
        "categories": ["Python"],
        "author": "Автор",
        "published_at": "2026-01-01",
    }

    article_html = """
    <div class="article-formatted-body">
        <p>Полный текст статьи</p>
    </div>
    """

    fake_client = FakeHTTPClient({
        tools.HABR_RSS_URL: FakeResponse(
            "<rss><channel></channel></rss>"
        ),
        article_url: FakeResponse(article_html),
    })

    monkeypatch.setattr(
        tools.httpx,
        "AsyncClient",
        lambda **kwargs: fake_client,
    )
    monkeypatch.setattr(
        tools,
        "fetch_habr_listing",
        AsyncMock(return_value=[listing_article]),
    )

    result = await tools.search_habr_articles("Python")

    assert result["total_found"] == 1
    assert result["articles"][0]["id"] == "habr_12345"


@pytest.mark.asyncio
async def test_search_habr_articles_deduplicates_rss_and_listing(
    monkeypatch,
):
    article_url = "https://habr.com/ru/articles/12345/"

    rss = """
    <rss><channel>
      <item>
        <title>Python статья</title>
        <guid>https://habr.com/ru/articles/12345/</guid>
        <description>RSS описание</description>
        <category>Python</category>
      </item>
    </channel></rss>
    """

    listing_article = {
        "id": "article_12345",
        "title": "Другое название",
        "url": article_url,
        "description": "Описание из каталога",
        "categories": [],
        "author": "",
        "published_at": "",
    }

    fake_client = FakeHTTPClient({
        tools.HABR_RSS_URL: FakeResponse(rss),
        article_url: FakeResponse(
            '<div class="article-formatted-body">Текст</div>'
        ),
    })

    monkeypatch.setattr(
        tools.httpx,
        "AsyncClient",
        lambda **kwargs: fake_client,
    )
    monkeypatch.setattr(
        tools,
        "fetch_habr_listing",
        AsyncMock(return_value=[listing_article]),
    )

    result = await tools.search_habr_articles("Python")

    assert result["total_found"] == 1
    assert result["articles"][0]["title"] == "Python статья"


@pytest.mark.asyncio
async def test_search_habr_articles_skips_article_without_content(
    monkeypatch,
):
    article_url = "https://habr.com/ru/articles/12345/"

    rss = """
    <rss><channel>
      <item>
        <title>Python статья</title>
        <guid>https://habr.com/ru/articles/12345/</guid>
        <description>Python</description>
      </item>
    </channel></rss>
    """

    fake_client = FakeHTTPClient({
        tools.HABR_RSS_URL: FakeResponse(rss),
        article_url: FakeResponse("<html><body>Нет текста</body></html>"),
    })

    monkeypatch.setattr(
        tools.httpx,
        "AsyncClient",
        lambda **kwargs: fake_client,
    )
    monkeypatch.setattr(
        tools,
        "fetch_habr_listing",
        AsyncMock(return_value=[]),
    )

    result = await tools.search_habr_articles("Python")

    assert result["articles"] == []
    assert result["total_found"] == 0


@pytest.mark.asyncio
async def test_search_habr_articles_handles_rss_http_error(monkeypatch):
    fake_client = FakeHTTPClient({
        tools.HABR_RSS_URL: httpx.ConnectError("Connection failed"),
    })

    monkeypatch.setattr(
        tools.httpx,
        "AsyncClient",
        lambda **kwargs: fake_client,
    )

    result = await tools.search_habr_articles("Python")

    assert "error" in result
    assert "Habr" in result["error"]


@pytest.mark.asyncio
async def test_search_habr_articles_handles_invalid_xml(monkeypatch):
    fake_client = FakeHTTPClient({
        tools.HABR_RSS_URL: FakeResponse("<rss><broken>"),
    })

    monkeypatch.setattr(
        tools.httpx,
        "AsyncClient",
        lambda **kwargs: fake_client,
    )

    result = await tools.search_habr_articles("Python")

    assert result == {
        "error": "Не удалось обработать ответ Habr."
    }


@pytest.mark.asyncio
async def test_search_habr_articles_limits_results(monkeypatch):
    article_urls = [
        f"https://habr.com/ru/articles/{i}/"
        for i in range(1, 4)
    ]

    items = "".join(
        f"""
        <item>
            <title>Python статья {i}</title>
            <guid>{url}</guid>
            <description>Python материал</description>
        </item>
        """
        for i, url in enumerate(article_urls, start=1)
    )

    rss = f"<rss><channel>{items}</channel></rss>"

    responses = {
        tools.HABR_RSS_URL: FakeResponse(rss),
    }

    for url in article_urls:
        responses[url] = FakeResponse(
            '<div class="article-formatted-body">Python текст</div>'
        )

    fake_client = FakeHTTPClient(responses)

    monkeypatch.setattr(
        tools.httpx,
        "AsyncClient",
        lambda **kwargs: fake_client,
    )
    monkeypatch.setattr(
        tools,
        "fetch_habr_listing",
        AsyncMock(return_value=[]),
    )

    result = await tools.search_habr_articles("Python", limit=2)

    assert result["total_found"] == 2


@pytest.mark.asyncio
async def test_search_habr_articles_clamps_limit(monkeypatch):
    fake_client = FakeHTTPClient({
        tools.HABR_RSS_URL: FakeResponse(
            "<rss><channel></channel></rss>"
        ),
    })

    monkeypatch.setattr(
        tools.httpx,
        "AsyncClient",
        lambda **kwargs: fake_client,
    )
    monkeypatch.setattr(
        tools,
        "fetch_habr_listing",
        AsyncMock(return_value=[]),
    )

    result = await tools.search_habr_articles("Python", limit=100)

    assert result["total_found"] == 0


# ---------------------------------------------------------------------
# execute_tool
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_execute_tool_unknown_tool():
    result = await tools.execute_tool(
        "unknown_tool",
        "{}",
        user_id=1,
    )

    assert result == {"error": "Unknown tool"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    [
        "{",
        "",
        "not json",
    ],
)
async def test_execute_tool_invalid_json(arguments):
    result = await tools.execute_tool(
        "get_my_profile",
        arguments,
        user_id=1,
    )

    assert result == {"error": "Invalid JSON arguments"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    [
        "[]",
        '"text"',
        "null",
        "123",
    ],
)
async def test_execute_tool_arguments_must_be_object(arguments):
    result = await tools.execute_tool(
        "get_my_profile",
        arguments,
        user_id=1,
    )

    assert result == {"error": "Arguments must be a JSON object"}


@pytest.mark.asyncio
async def test_execute_tool_profile_rejects_arguments():
    result = await tools.execute_tool(
        "get_my_profile",
        '{"user_id": 100}',
        user_id=1,
    )

    assert result == {
        "error": "This tool accepts no arguments"
    }


@pytest.mark.asyncio
async def test_execute_tool_checklists_rejects_arguments():
    result = await tools.execute_tool(
        "get_my_checklists",
        '{"user_id": 100}',
        user_id=1,
    )

    assert result == {
        "error": "This tool accepts no arguments"
    }


@pytest.mark.asyncio
async def test_execute_tool_calls_profile(monkeypatch):
    expected = {"name": "Иван"}

    handler = AsyncMock(return_value=expected)

    monkeypatch.setattr(tools, "get_my_profile", handler)

    result = await tools.execute_tool(
        "get_my_profile",
        "{}",
        user_id=42,
    )

    assert result == expected
    handler.assert_awaited_once_with(user_id=42)


@pytest.mark.asyncio
async def test_execute_tool_calls_checklists(monkeypatch):
    expected = {"checklists": []}

    handler = AsyncMock(return_value=expected)

    monkeypatch.setattr(tools, "get_my_checklists", handler)

    result = await tools.execute_tool(
        "get_my_checklists",
        "{}",
        user_id=42,
    )

    assert result == expected
    handler.assert_awaited_once_with(user_id=42)


@pytest.mark.asyncio
async def test_execute_tool_habr_rejects_unexpected_arguments():
    result = await tools.execute_tool(
        "search_habr_articles",
        json.dumps({
            "query": "Python",
            "unexpected": True,
        }),
        user_id=1,
    )

    assert result == {"error": "Unexpected tool arguments"}


@pytest.mark.asyncio
async def test_execute_tool_habr_requires_string_query():
    result = await tools.execute_tool(
        "search_habr_articles",
        '{"query": 123}',
        user_id=1,
    )

    assert result == {"error": "query must be a string"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "limit",
    [
        True,
        False,
        "5",
        5.5,
        None,
    ],
)
async def test_execute_tool_habr_requires_integer_limit(limit):
    result = await tools.execute_tool(
        "search_habr_articles",
        json.dumps({
            "query": "Python",
            "limit": limit,
        }),
        user_id=1,
    )

    assert result == {"error": "limit must be an integer"}


@pytest.mark.asyncio
async def test_execute_tool_calls_habr_search(monkeypatch):
    expected = {
        "query": "Python",
        "articles": [],
        "total_found": 0,
    }

    handler = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        tools,
        "search_habr_articles",
        handler,
    )

    result = await tools.execute_tool(
        "search_habr_articles",
        '{"query": "Python", "limit": 3}',
        user_id=1,
    )

    assert result == expected
    handler.assert_awaited_once_with(
        query="Python",
        limit=3,
    )


@pytest.mark.asyncio
async def test_execute_tool_habr_uses_default_limit(monkeypatch):
    handler = AsyncMock(return_value={"articles": []})

    monkeypatch.setattr(
        tools,
        "search_habr_articles",
        handler,
    )

    await tools.execute_tool(
        "search_habr_articles",
        '{"query": "Python"}',
        user_id=1,
    )

    handler.assert_awaited_once_with(
        query="Python",
        limit=5,
    )
    

# ---------------------------------------------------------------------
# request_access
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_execute_tool_request_access_success(monkeypatch):
    expected = {
        "request": {
            "id": "REQ-12345678",
            "user_id": 42,
            "service": "jira",
            "status": "pending",
        },
        "created": True,
    }

    handler = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        tools,
        "create_access_request",
        handler,
    )

    result = await tools.execute_tool(
        "request_access",
        '{"service": "jira"}',
        user_id=42,
    )

    assert result == {
        "success": True,
        **expected,
    }

    handler.assert_awaited_once_with(
        user_id=42,
        service="jira",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    [
        "{}",
        '{"unexpected": "jira"}',
        '{"service": "jira", "user_id": 100}',
    ],
)
async def test_execute_tool_request_access_requires_exact_arguments(
    arguments,
):
    result = await tools.execute_tool(
        "request_access",
        arguments,
        user_id=42,
    )

    assert result == {"error": "Expected service argument"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "service",
    [
        123,
        True,
        False,
        None,
        [],
        {},
    ],
)
async def test_execute_tool_request_access_requires_string_service(
    service,
):
    result = await tools.execute_tool(
        "request_access",
        json.dumps({"service": service}),
        user_id=42,
    )

    assert result == {"error": "service must be a string"}


@pytest.mark.asyncio
async def test_execute_tool_request_access_handles_unsupported_service(
    monkeypatch,
):
    handler = AsyncMock(
        side_effect=tools.UnsupportedServiceError(
            "Service 'github' is not supported"
        )
    )

    monkeypatch.setattr(
        tools,
        "create_access_request",
        handler,
    )

    result = await tools.execute_tool(
        "request_access",
        '{"service": "github"}',
        user_id=42,
    )

    assert result == {
        "error": "Service 'github' is not supported"
    }


@pytest.mark.asyncio
async def test_execute_tool_request_access_returns_existing_request(
    monkeypatch,
):
    existing_request = {
        "id": "REQ-12345678",
        "user_id": 42,
        "service": "jira",
        "status": "pending",
    }

    handler = AsyncMock(
        return_value={
            "request": existing_request,
            "created": False,
        }
    )

    monkeypatch.setattr(
        tools,
        "create_access_request",
        handler,
    )

    result = await tools.execute_tool(
        "request_access",
        '{"service": "jira"}',
        user_id=42,
    )

    assert result["success"] is True
    assert result["created"] is False
    assert result["request"] == existing_request


@pytest.mark.asyncio
async def test_execute_tool_request_access_propagates_unexpected_error(
    monkeypatch,
):
    handler = AsyncMock(
        side_effect=RuntimeError("Database unavailable")
    )

    monkeypatch.setattr(
        tools,
        "create_access_request",
        handler,
    )

    with pytest.raises(RuntimeError, match="Database unavailable"):
        await tools.execute_tool(
            "request_access",
            '{"service": "jira"}',
            user_id=42,
        )

    handler.assert_awaited_once_with(
        user_id=42,
        service="jira",
    )


# ---------------------------------------------------------------------
# get_access_status
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_execute_tool_get_access_status_success(monkeypatch):
    expected = {
        "id": "REQ-12345678",
        "user_id": 42,
        "service": "jira",
        "status": "pending",
    }

    handler = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        tools,
        "get_access_request_status",
        handler,
    )

    result = await tools.execute_tool(
        "get_access_status",
        '{"request_id": "REQ-12345678"}',
        user_id=42,
    )

    assert result == {
        "success": True,
        "request": expected,
    }

    handler.assert_awaited_once_with(
        user_id=42,
        request_id="REQ-12345678",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    [
        "{}",
        '{"request_id": "REQ-12345678", "user_id": 100}',
        '{"id": "REQ-12345678"}',
    ],
)
async def test_execute_tool_get_access_status_requires_exact_arguments(
    arguments,
):
    result = await tools.execute_tool(
        "get_access_status",
        arguments,
        user_id=42,
    )

    assert result == {"error": "Expected request_id argument"}


@pytest.mark.asyncio
async def test_execute_tool_get_access_status_requires_string_id():
    result = await tools.execute_tool(
        "get_access_status",
        '{"request_id": 123}',
        user_id=42,
    )

    assert result == {"error": "request_id must be a string"}


@pytest.mark.asyncio
async def test_execute_tool_get_access_status_not_found(monkeypatch):
    handler = AsyncMock(
        side_effect=tools.AccessRequestNotFoundError()
    )

    monkeypatch.setattr(
        tools,
        "get_access_request_status",
        handler,
    )

    result = await tools.execute_tool(
        "get_access_status",
        '{"request_id": "REQ-UNKNOWN"}',
        user_id=42,
    )

    assert result == {"error": "Access request not found"}


# ---------------------------------------------------------------------
# get_my_access_requests
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_execute_tool_get_my_access_requests_success(monkeypatch):
    expected = [
        {"id": "REQ-12345678", "service": "jira"},
        {"id": "REQ-87654321", "service": "confluence"},
    ]

    handler = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        tools,
        "get_my_access_requests",
        handler,
    )

    result = await tools.execute_tool(
        "get_my_access_requests",
        "{}",
        user_id=42,
    )

    assert result == {
        "success": True,
        "requests": expected,
    }

    handler.assert_awaited_once_with(user_id=42)


@pytest.mark.asyncio
async def test_execute_tool_get_my_access_requests_rejects_arguments():
    result = await tools.execute_tool(
        "get_my_access_requests",
        '{"user_id": 100}',
        user_id=42,
    )

    assert result == {
        "error": "This tool accepts no arguments"
    }


# ---------------------------------------------------------------------
# get_my_team
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_my_team_user_not_found(monkeypatch):
    get_user_mock = AsyncMock(return_value=None)

    monkeypatch.setattr(
        tools,
        "session_factory",
        lambda: FakeSessionContext(),
    )
    monkeypatch.setattr(
        tools,
        "get_user_by_id",
        get_user_mock,
    )

    result = await tools.get_my_team(user_id=42)

    assert result == {"error": "Current user not found"}
    get_user_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_my_team_without_team(monkeypatch):
    user = make_user(team=None)

    monkeypatch.setattr(
        tools,
        "session_factory",
        lambda: FakeSessionContext(),
    )
    monkeypatch.setattr(
        tools,
        "get_user_by_id",
        AsyncMock(return_value=user),
    )

    result = await tools.get_my_team(user_id=42)

    assert result == {
        "team": None,
        "members": [],
    }


@pytest.mark.asyncio
async def test_get_my_team_returns_members(monkeypatch):
    user = make_user(team="Backend")

    members = [
        make_user(
            name="Анна",
            position="QA Engineer",
            department="IT",
        ),
        make_user(
            name="Иван",
            position="Developer",
            department="IT",
        ),
    ]

    class FakeScalars:
        def all(self):
            return members

    class FakeResult:
        def scalars(self):
            return FakeScalars()

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def execute(self, query):
            return FakeResult()

    monkeypatch.setattr(
        tools,
        "session_factory",
        FakeSession,
    )
    monkeypatch.setattr(
        tools,
        "get_user_by_id",
        AsyncMock(return_value=user),
    )

    result = await tools.get_my_team(user_id=42)

    assert result == {
        "team": "Backend",
        "members": [
            {
                "name": "Анна",
                "position": "QA Engineer",
                "department": "IT",
            },
            {
                "name": "Иван",
                "position": "Developer",
                "department": "IT",
            },
        ],
    }


@pytest.mark.asyncio
async def test_execute_tool_calls_get_my_team(monkeypatch):
    expected = {
        "team": "Backend",
        "members": [],
    }

    handler = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        tools,
        "get_my_team",
        handler,
    )

    result = await tools.execute_tool(
        "get_my_team",
        "{}",
        user_id=42,
    )

    assert result == expected
    handler.assert_awaited_once_with(user_id=42)


@pytest.mark.asyncio
async def test_execute_tool_get_my_team_rejects_arguments():
    result = await tools.execute_tool(
        "get_my_team",
        '{"user_id": 100}',
        user_id=42,
    )

    assert result == {
        "error": "This tool accepts no arguments"
    }

# ---------------------------------------------------------------------
# time_off tools
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_execute_tool_time_off_calls_handler(monkeypatch):
    expected = {"success": True, "requests": []}
    handler = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        tools,
        "execute_time_off_tool",
        handler,
    )

    result = await tools.execute_tool(
        "get_my_time_off_requests",
        "{}",
        user_id=42,
    )

    assert result == expected
    handler.assert_awaited_once_with(
        "get_my_time_off_requests",
        {},
        user_id=42,
    )


@pytest.mark.asyncio
async def test_execute_tool_time_off_passes_arguments(monkeypatch):
    expected = {"success": True}
    handler = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        tools,
        "execute_time_off_tool",
        handler,
    )

    result = await tools.execute_tool(
        "prepare_time_off_request",
        '{"date": "2026-12-01"}',
        user_id=42,
    )

    assert result == expected
    handler.assert_awaited_once_with(
        "prepare_time_off_request",
        {"date": "2026-12-01"},
        user_id=42,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    [
        "{",
        "",
        "not json",
    ],
)
async def test_execute_tool_time_off_invalid_json(arguments):
    result = await tools.execute_tool(
        "create_time_off_request",
        arguments,
        user_id=42,
    )

    assert result == {"error": "Invalid JSON arguments"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    [
        "[]",
        '"text"',
        "null",
        "123",
    ],
)
async def test_execute_tool_time_off_arguments_must_be_object(
    arguments,
):
    result = await tools.execute_tool(
        "create_time_off_request",
        arguments,
        user_id=42,
    )

    assert result == {
        "error": "Arguments must be a JSON object"
    }
