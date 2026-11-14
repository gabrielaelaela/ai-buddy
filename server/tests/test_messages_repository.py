
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from src.repositories.messages import create_message, get_user_messages


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["user", "assistant"])
async def test_create_message(role):
    """Создаёт сообщение с указанной ролью."""
    session = MagicMock()
    session.flush = AsyncMock()

    result = await create_message(
        session,
        user_id=5,
        content="Привет!",
        role=role,
    )

    assert result.user_id == 5
    assert result.content == "Привет!"
    assert result.role == role
    assert result.sources == []

    session.add.assert_called_once_with(result)
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_message_with_sources():
    """Сохраняет переданные источники."""
    session = MagicMock()
    session.flush = AsyncMock()

    sources = [
        {"title": "Документация", "url": "https://example.com"}
    ]

    result = await create_message(
        session,
        user_id=5,
        content="Ответ с источником",
        role="assistant",
        sources=sources,
    )

    assert result.sources == sources
    session.add.assert_called_once_with(result)
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_message_with_none_sources():
    """Заменяет None в источниках на пустой список."""
    session = MagicMock()
    session.flush = AsyncMock()

    result = await create_message(
        session,
        user_id=5,
        content="Ответ",
        role="assistant",
        sources=None,
    )

    assert result.sources == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "content", "error"),
    [
        ("system", "Текст", "role must be 'user' or 'assistant'"),
        ("", "Текст", "role must be 'user' or 'assistant'"),
        ("user", "", "content must not be blank"),
        ("assistant", "   ", "content must not be blank"),
    ],
)
async def test_create_message_validation(role, content, error):
    """Отклоняет недопустимую роль или пустой текст."""
    session = MagicMock()
    session.flush = AsyncMock()

    with pytest.raises(ValueError, match=error):
        await create_message(
            session,
            user_id=5,
            content=content,
            role=role,
        )

    session.add.assert_not_called()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_user_messages_returns_messages():
    """Возвращает сообщения пользователя."""
    messages = [
        SimpleNamespace(message_id=1, content="Первое"),
        SimpleNamespace(message_id=2, content="Второе"),
    ]

    session = MagicMock()
    session.scalars = AsyncMock(return_value=messages)

    result = await get_user_messages(session, user_id=5)

    assert result == messages
    session.scalars.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_user_messages_returns_empty_list():
    """Возвращает пустой список, если сообщений нет."""
    session = MagicMock()
    session.scalars = AsyncMock(return_value=[])

    result = await get_user_messages(session, user_id=5)

    assert result == []


@pytest.mark.asyncio
async def test_get_user_messages_builds_query():
    """Проверяет фильтрацию, сортировку и пагинацию."""
    session = MagicMock()
    session.scalars = AsyncMock(return_value=[])

    await get_user_messages(
        session,
        user_id=5,
        limit=20,
        offset=10,
    )

    statement = session.scalars.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled).upper()

    assert "FROM MESSAGES" in sql
    assert "WHERE" in sql
    assert "ORDER BY" in sql
    assert "LIMIT" in sql
    assert "OFFSET" in sql

    assert 5 in compiled.params.values()
    assert 20 in compiled.params.values()
    assert 10 in compiled.params.values()



@pytest.mark.asyncio
async def test_get_user_messages_without_limit():
    """Позволяет получить всю историю без ограничения количества."""
    session = MagicMock()
    session.scalars = AsyncMock(return_value=[])

    await get_user_messages(
        session,
        user_id=5,
        limit=None,
    )

    statement = session.scalars.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled).upper()

    assert "LIMIT ALL" in sql



@pytest.mark.asyncio
async def test_get_user_messages_with_default_pagination():
    """Использует лимит 100 и смещение 0 по умолчанию."""
    session = MagicMock()
    session.scalars = AsyncMock(return_value=[])

    await get_user_messages(session, user_id=5)

    statement = session.scalars.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())

    assert 100 in compiled.params.values()
    assert 0 in compiled.params.values()


@pytest.mark.asyncio
@pytest.mark.parametrize("limit", [0, -1, -100])
async def test_get_user_messages_rejects_invalid_limit(limit):
    """Не принимает нулевой или отрицательный лимит."""
    session = MagicMock()
    session.scalars = AsyncMock()

    with pytest.raises(ValueError, match="limit must be positive"):
        await get_user_messages(
            session,
            user_id=5,
            limit=limit,
        )

    session.scalars.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("offset", [-1, -10])
async def test_get_user_messages_rejects_negative_offset(offset):
    """Не принимает отрицательное смещение."""
    session = MagicMock()
    session.scalars = AsyncMock()

    with pytest.raises(ValueError, match="offset must not be negative"):
        await get_user_messages(
            session,
            user_id=5,
            offset=offset,
        )

    session.scalars.assert_not_awaited()
