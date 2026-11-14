
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

import src.handlers.users as handler


class FakeAsyncContextManager:
    """Имитирует асинхронный контекстный менеджер сессии."""

    def __init__(self, session):
        self.session = session

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class FakeSessionFactory:
    """Имитирует фабрику сессий."""

    def __init__(self, session):
        self.session = session

    def __call__(self):
        return FakeAsyncContextManager(self.session)


def make_user(user_id, name, buddy_id=None):
    return SimpleNamespace(
        user_id=user_id,
        name=name,
        position="Разработчик",
        buddy_id=buddy_id,
    )


@pytest.mark.asyncio
async def test_get_users_returns_empty_list(monkeypatch):
    """Возвращает пустой список, если подходящих пользователей нет."""
    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[], []])

    monkeypatch.setattr(
        handler,
        "session_factory",
        FakeSessionFactory(session),
    )

    result = await handler.get_users()

    assert result == []
    assert session.scalars.await_count == 2


@pytest.mark.asyncio
async def test_get_users_returns_intern(monkeypatch):
    """Возвращает стажёра с соответствующей ролью."""
    intern = make_user(1, "Иван Иванов", buddy_id=2)

    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[intern], [2]])

    monkeypatch.setattr(
        handler,
        "session_factory",
        FakeSessionFactory(session),
    )

    result = await handler.get_users()

    assert result == [
        {
            "user_id": 1,
            "name": "Иван Иванов",
            "position": "Разработчик",
            "role": "Стажёр",
        }
    ]


@pytest.mark.asyncio
async def test_get_users_returns_curator(monkeypatch):
    """Возвращает куратора, у которого нет собственного бадди."""
    curator = make_user(2, "Пётр Петров")

    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[curator], [2]])

    monkeypatch.setattr(
        handler,
        "session_factory",
        FakeSessionFactory(session),
    )

    result = await handler.get_users()

    assert result == [
        {
            "user_id": 2,
            "name": "Пётр Петров",
            "position": "Разработчик",
            "role": "Куратор",
        }
    ]


@pytest.mark.asyncio
async def test_get_users_returns_intern_and_curator(monkeypatch):
    """Возвращает пользователя с обеими ролями."""
    user = make_user(1, "Иван Иванов", buddy_id=2)

    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[user], [1, 2]])

    monkeypatch.setattr(
        handler,
        "session_factory",
        FakeSessionFactory(session),
    )

    result = await handler.get_users()

    assert result == [
        {
            "user_id": 1,
            "name": "Иван Иванов",
            "position": "Разработчик",
            "role": "Стажёр / Куратор",
        }
    ]


@pytest.mark.asyncio
async def test_get_users_returns_multiple_users(monkeypatch):
    """Возвращает нескольких пользователей с правильными ролями."""
    users = [
        make_user(1, "Анна", buddy_id=3),
        make_user(2, "Борис"),
        make_user(3, "Виктор", buddy_id=1),
    ]

    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[users, [1, 3]])

    monkeypatch.setattr(
        handler,
        "session_factory",
        FakeSessionFactory(session),
    )

    result = await handler.get_users()

    assert len(result) == 3
    assert [user["name"] for user in result] == [
        "Анна",
        "Борис",
        "Виктор",
    ]

    assert [user["role"] for user in result] == [
        "Стажёр / Куратор",
        "Куратор",
        "Стажёр / Куратор",
    ]


@pytest.mark.asyncio
async def test_get_users_builds_queries(monkeypatch):
    """Проверяет SQL-запросы для получения пользователей и кураторов."""
    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[], []])

    monkeypatch.setattr(
        handler,
        "session_factory",
        FakeSessionFactory(session),
    )

    await handler.get_users()

    assert session.scalars.await_count == 2

    users_query = session.scalars.await_args_list[0].args[0]
    curators_query = session.scalars.await_args_list[1].args[0]

    users_sql = str(
        users_query.compile(dialect=postgresql.dialect())
    ).upper()

    curators_sql = str(
        curators_query.compile(dialect=postgresql.dialect())
    ).upper()

    assert "FROM USERS" in users_sql
    assert "ORDER BY USERS.NAME" in users_sql
    assert "BUDDY_ID IS NOT NULL" in users_sql
    assert " OR " in users_sql

    assert "SELECT DISTINCT" in curators_sql
    assert "BUDDY_ID" in curators_sql
    assert "BUDDY_ID IS NOT NULL" in curators_sql
