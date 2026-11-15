
"""Tools scoped to the user selected by the server."""
import asyncio
import json
import logging
import re
import xml.etree.ElementTree as ET

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select

from .time_off import execute_time_off_tool
from src.database import session_factory
from src.repositories.users import get_user_by_id
from src.services.checklists import get_user_checklists
from src.models import User
from src.services.access_service import (
    request_access as create_access_request,
    get_access_request_status,
    get_my_access_requests,
    UnsupportedServiceError,
    AccessRequestNotFoundError,
)

logger = logging.getLogger(__name__)

HABR_RSS_URL = "https://habr.com/ru/rss/companies/avito/articles/?fl=ru"
HABR_COMPANY_URL = "https://habr.com/ru/companies/avito/articles/"

HABR_LISTING_PAGES = 100

HABR_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; AIBuddy/1.0)",
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_my_time_off_requests",
            "description": (
                "Получить собственные заявки на отгул с датами и статусами: "
                "только неотменённые, на сегодня и будущие даты по Москве. "
                "Не принимает user_id."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "prepare_time_off_request",
            "description": (
                "Проверить отгул на дату и запросить подтверждение. "
                "Самостоятельно переведи дату пользователя в YYYY-MM-DD. "
                "Заявка ещё не создаётся."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Дата отгула YYYY-MM-DD",
                    },
                },
                "required": ["date"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_time_off_request",
            "description": (
                "Создать отгул только после отдельного подтверждения "
                "предыдущего вопроса с точной датой."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Подтверждённая дата YYYY-MM-DD",
                    },
                },
                "required": ["date"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_time_off_request",
            "description": (
                "Отменить собственную заявку, только если она ожидает рассмотрения. "
                "ID возьми из списка собственных заявок."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "request_id": {
                        "type": "integer",
                        "minimum": 1,
                    },
                },
                "required": ["request_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_profile",
            "description": (
                "Получить актуальный профиль текущего пользователя: имя, "
                "должность, отдел, команда, бадди и руководитель. "
                "Вызывай для персональных вопросов. Не принимает user_id."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_team",
            "description": (
                "Получить состав команды текущего пользователя: "
                "имена сотрудников, должности и отделы. "
                "Вызывай, когда пользователь спрашивает о своей команде "
                "или коллегах из своей команды. Не принимает user_id."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_checklists",
            "description": (
                "Получить назначенные текущему пользователю чек-листы "
                "со всеми шагами, описаниями, статусами и дедлайнами. "
                "Не принимает user_id."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_habr_articles",
            "description": (
                "Искать и читать статьи компании Avito на Habr. "
                "Вызывай, когда пользователь спрашивает о технологиях, "
                "разработке, тестировании, инженерных практиках, "
                "команде или опыте Avito и ответ может содержаться "
                "в публикациях компании. Возвращает содержание статей "
                "и ссылки на оригиналы."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Тема или поисковый запрос для поиска статей.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Количество статей, от 1 до 5.",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    
    {
        "type": "function",
        "function": {
            "name": "request_access",
            "description": (
                "Создать заявку на доступ к Confluence или Jira "
                "для текущего пользователя. Вызывай, когда пользователь "
                "просит запросить или оформить доступ. "
                "Не утверждай, что доступ уже предоставлен."
                "Если заявка на этот сервис уже существует "
                "со статусом pending или approved, повторную "
                "заявку не создавай. Сообщи пользователю "
                "о существующей заявке и её статусе."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "service": {
                        "type": "string",
                        "enum": ["confluence", "jira"],
                        "description": "Сервис, к которому нужен доступ."
                    }
                },
                "required": ["service"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_access_status",
            "description": (
                "Проверить статус собственной заявки "
                "на доступ к Confluence или Jira."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "request_id": {
                        "type": "string",
                        "description": "ID заявки."
                    }
                },
                "required": ["request_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_access_requests",
            "description": (
                "Получить список собственных заявок "
                "на доступ к корпоративным сервисам."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
]

async def fetch_habr_listing(client: httpx.AsyncClient) -> list[dict]:
    """Получает метаданные статей с нескольких страниц блога AvitoTech."""

    async def fetch_page(page: int) -> list[dict]:
        url = f"{HABR_COMPANY_URL}page{page}/"

        try:
            response = await client.get(url)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")
            articles = []

            for item in soup.select("article.tm-articles-list__item"):
                title_element = item.select_one("a.tm-title__link")
                if title_element is None:
                    continue

                href = title_element.get("href")
                title = title_element.get_text(" ", strip=True)

                if not href or not title:
                    continue

                url = str(httpx.URL(HABR_COMPANY_URL).join(href))

                author_element = item.select_one(
                    "a.tm-user-info__username"
                )
                time_element = item.select_one("time[datetime]")

                categories = [
                    element.get_text(" ", strip=True)
                    for element in item.select(
                        ".tm-publication-hubs a"
                    )
                ]

                articles.append({
                    "id": item.get("id"),
                    "title": title,
                    "url": url,
                    "description": "",
                    "categories": categories,
                    "author": (
                        author_element.get_text(" ", strip=True)
                        if author_element else ""
                    ),
                    "published_at": (
                        time_element.get("datetime", "")
                        if time_element else ""
                    ),
                })

            return articles

        except httpx.HTTPError:
            logger.exception("Failed to fetch Habr listing page %s", page)
            return []

    # Загружаем страницы параллельно, но с ограниченной конкуренцией.
    semaphore = asyncio.Semaphore(4)

    async def limited_fetch(page: int) -> list[dict]:
        async with semaphore:
            return await fetch_page(page)

    results = await asyncio.gather(
        *[
            limited_fetch(page)
            for page in range(1, HABR_LISTING_PAGES + 1)
        ]
    )

    return [
        article
        for page_articles in results
        for article in page_articles
    ]


async def get_my_profile(*, user_id: int) -> dict:
    async with session_factory() as session:
        user = await get_user_by_id(session, user_id=user_id)

        if user is None:
            return {"error": "Current user not found"}

        buddy = (
            await get_user_by_id(session, user_id=user.buddy_id)
            if user.buddy_id else None
        )
        lead = (
            await get_user_by_id(session, user_id=user.lead_id)
            if user.lead_id else None
        )

        return {
            "name": user.name,
            "position": user.position,
            "department": user.department,
            "team": user.team,
            "buddy": buddy.name if buddy else None,
            "lead": lead.name if lead else None,
        }

async def get_my_team(*, user_id: int) -> dict:
    """Получает состав команды текущего пользователя."""

    async with session_factory() as session:
        current_user = await get_user_by_id(
            session,
            user_id=user_id,
        )

        if current_user is None:
            return {"error": "Current user not found"}

        if not current_user.team:
            return {
                "team": None,
                "members": [],
            }

        result = await session.execute(
            select(User)
            .where(User.team == current_user.team)
            .order_by(User.name)
        )

        members = result.scalars().all()

        return {
            "team": current_user.team,
            "members": [
                {
                    "name": member.name,
                    "position": member.position,
                    "department": member.department,
                }
                for member in members
            ],
        }

async def get_my_checklists(*, user_id: int) -> dict:
    return {
        "checklists": await get_user_checklists(user_id=user_id),
        "deadline_timezone": "Europe/Moscow",
    }


async def search_habr_articles(
    query: str,
    limit: int = 5,
) -> dict:
    """Search and read Avito articles on Habr using RSS."""

    query = query.strip()

    if not query:
        return {"error": "Search query cannot be empty"}

    limit = max(1, min(limit, 5))

    timeout = httpx.Timeout(20.0, connect=10.0)

    try:
        async with httpx.AsyncClient(
            headers=HABR_HEADERS,
            timeout=timeout,
            follow_redirects=True,
        ) as client:

            # Получаем RSS компании Avito.
            response = await client.get(HABR_RSS_URL)
            response.raise_for_status()

            root = ET.fromstring(response.content)
            items = root.findall(".//item")

            query_words = {
                word.lower()
                for word in re.findall(r"\w+", query)
                if len(word) > 2
            }

            if not query_words:
                return {
                    "query": query,
                    "articles": [],
                    "total_found": 0,
                }

            
            # Извлекаем метаданные публикаций из RSS.
            articles_by_id = {}

            for item in items:
                title = item.findtext("title", default="")
                link = item.findtext("guid") or item.findtext("link", default="")
                description_html = item.findtext("description", default="")
                pub_date = item.findtext("pubDate", default="")

                creator_element = item.find(
                    "{http://purl.org/dc/elements/1.1/}creator"
                )
                creator = (
                    creator_element.text
                    if creator_element is not None
                    else ""
                )

                categories = [
                    category.text
                    for category in item.findall("category")
                    if category.text
                ]

                description = BeautifulSoup(
                    description_html,
                    "html.parser",
                ).get_text(" ", strip=True)

                if not link:
                    continue

                id_match = re.search(r"/articles/(\d+)/", link)
                article_id = id_match.group(1) if id_match else link

                articles_by_id[article_id] = {
                    "title": title,
                    "url": link,
                    "description": description,
                    "categories": categories,
                    "author": creator,
                    "published_at": pub_date,
                }

            # Дополняем RSS статьями из каталога AvitoTech.
            listing_articles = await fetch_habr_listing(client)

            for article in listing_articles:
                article_id = article.get("id")

                if not article_id:
                    id_match = re.search(
                        r"/articles/(\d+)/",
                        article["url"],
                    )
                    article_id = id_match.group(1) if id_match else None

                if not article_id:
                    continue

                # Если статья уже есть в RSS, сохраняем более полные данные RSS.
                articles_by_id.setdefault(article_id, article)

            # Оцениваем релевантность всех найденных публикаций.
            candidates = []

            for article in articles_by_id.values():
                title = article["title"]
                description = article["description"]
                categories = article["categories"]

                metadata = (
                    title + " "
                    + description + " "
                    + " ".join(categories)
                ).lower()

                score = sum(
                    3 if word in title.lower()
                    else 2 if word in " ".join(categories).lower()
                    else 1 if word in metadata
                    else 0
                    for word in query_words
                )

                if score > 0:
                    candidates.append({
                        **article,
                        "score": score,
                    })


            # Загружаем полные тексты только выбранных статей.
            async def fetch_article(article: dict) -> dict | None:
                try:
                    result = await client.get(article["url"])
                    result.raise_for_status()

                    soup = BeautifulSoup(
                        result.text,
                        "html.parser",
                    )

                    content_element = soup.select_one(
                        ".article-formatted-body"
                    )

                    if content_element is None:
                        logger.warning(
                            "Article content not found: %s",
                            article["url"],
                        )
                        return None

                    for element in content_element(
                        ["script", "style", "noscript", "iframe"]
                    ):
                        element.decompose()

                    content = content_element.get_text(
                        "\n",
                        strip=True,
                    )

                    content = re.sub(
                        r"\n{3,}",
                        "\n\n",
                        content,
                    )

                    if not content:
                        return None

                    article_id_match = re.search(
                        r"/articles/(\d+)/",
                        article["url"],
                    )

                    article_id = (
                        article_id_match.group(1)
                        if article_id_match
                        else article["url"]
                    )

                    return {
                        "id": f"habr_{article_id}",
                        "title": article["title"],
                        "url": article["url"],
                        "content": content[:15000],
                        "author": article["author"],
                        "published_at": article["published_at"],
                        "categories": article["categories"],
                    }

                except httpx.HTTPError:
                    logger.exception(
                        "Failed to fetch Habr article: %s",
                        article["url"],
                    )
                    return None

            selected_candidates = candidates[:limit]

            results = await asyncio.gather(
                *[
                    fetch_article(article)
                    for article in selected_candidates
                ]
            )

            articles = [
                article
                for article in results
                if article is not None
            ]

            return {
                "query": query,
                "articles": articles,
                "total_found": len(articles),
                "search_scope": HABR_COMPANY_URL,
            }

    except httpx.HTTPError:
        logger.exception("Habr RSS request failed")
        return {
            "error": "Не удалось получить статьи с Habr. Попробуй позже."
        }

    except (ET.ParseError, ValueError, KeyError, TypeError):
        logger.exception("Failed to process Habr RSS")
        return {
            "error": "Не удалось обработать ответ Habr."
        }


async def execute_tool(
    name: str,
    arguments: str,
    *,
    user_id: int,
) -> dict:
    if name in {
        "get_my_time_off_requests",
        "prepare_time_off_request",
        "create_time_off_request",
        "cancel_time_off_request",
    }:
        try:
            params = json.loads(arguments)
        except (ValueError, TypeError):
            return {"error": "Invalid JSON arguments"}
        if not isinstance(params, dict):
            return {"error": "Arguments must be a JSON object"}
        return await execute_time_off_tool(
            name, params, user_id=user_id,
        )

    handlers = {
        "get_my_profile": get_my_profile,
        "get_my_checklists": get_my_checklists,
        "search_habr_articles": search_habr_articles,
        "get_my_team": get_my_team,
        "request_access": create_access_request,
        "get_access_status": get_access_request_status,
        "get_my_access_requests": get_my_access_requests,
    }

    if name not in handlers:
        return {"error": "Unknown tool"}

    try:
        params = json.loads(arguments)
    except (ValueError, TypeError):
        return {"error": "Invalid JSON arguments"}

    if not isinstance(params, dict):
        return {"error": "Arguments must be a JSON object"}

    if name in {"get_my_profile", "get_my_checklists", "get_my_team",}:
        if params != {}:
            return {"error": "This tool accepts no arguments"}

        return await handlers[name](user_id=user_id)

    if name == "search_habr_articles":
        if set(params) - {"query", "limit"}:
            return {"error": "Unexpected tool arguments"}

        query = params.get("query")
        limit = params.get("limit", 5)

        if not isinstance(query, str):
            return {"error": "query must be a string"}

        if isinstance(limit, bool) or not isinstance(limit, int):
            return {"error": "limit must be an integer"}

        return await search_habr_articles(
            query=query,
            limit=limit,
        )
    
    
    if name == "request_access":
        if set(params) != {"service"}:
            return {"error": "Expected service argument"}

        service = params.get("service")

        if not isinstance(service, str):
            return {"error": "service must be a string"}

        try:
            result = await create_access_request(
                user_id=user_id,
                service=service,
            )
            return {
                "success": True,
                **result,
            }
        except UnsupportedServiceError as error:
            return {"error": str(error)}

    if name == "get_access_status":
        if set(params) != {"request_id"}:
            return {"error": "Expected request_id argument"}

        request_id = params.get("request_id")

        if not isinstance(request_id, str):
            return {"error": "request_id must be a string"}

        try:
            request = await get_access_request_status(
                user_id=user_id,
                request_id=request_id,
            )
            return {
                "success": True,
                "request": request,
            }
        except AccessRequestNotFoundError:
            return {"error": "Access request not found"}

    if name == "get_my_access_requests":
        if params != {}:
            return {"error": "This tool accepts no arguments"}

        requests = await get_my_access_requests(user_id=user_id)

        return {
            "success": True,
            "requests": requests,
        }


    return {"error": "Unknown tool"}
