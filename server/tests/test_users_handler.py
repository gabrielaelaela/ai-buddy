from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

import src.handlers.users as handler


class FakeAsyncContextManager:
    def __init__(self, session):
        self.session = session

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class FakeSessionFactory:
    def __init__(self, session):
        self.session = session

    def __call__(self):
        return FakeAsyncContextManager(self.session)


def make_user(user_id, name, buddy_id=None, lead_id=None):
    return SimpleNamespace(
        user_id=user_id,
        name=name,
        position="Разработчик",
        buddy_id=buddy_id,
        lead_id=lead_id,
    )


@pytest.mark.asyncio
async def test_get_users_returns_empty_list(monkeypatch):
    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[], []])
    monkeypatch.setattr(handler, "session_factory", FakeSessionFactory(session))

    assert await handler.get_users() == []
    assert session.scalars.await_count == 2


@pytest.mark.asyncio
async def test_get_users_returns_intern(monkeypatch):
    intern = make_user(1, "Анна Смирнова", buddy_id=2, lead_id=3)
    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[intern], [2]])
    monkeypatch.setattr(handler, "session_factory", FakeSessionFactory(session))

    assert await handler.get_users() == [{
        "user_id": 1,
        "name": "Анна Смирнова",
        "position": "Разработчик",
        "role": "Стажёр",
    }]


@pytest.mark.asyncio
async def test_get_users_returns_curator(monkeypatch):
    curator = make_user(2, "Иван Петров", lead_id=3)
    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[curator], [2]])
    monkeypatch.setattr(handler, "session_factory", FakeSessionFactory(session))

    assert await handler.get_users() == [{
        "user_id": 2,
        "name": "Иван Петров",
        "position": "Разработчик",
        "role": "Куратор",
    }]


@pytest.mark.asyncio
async def test_get_users_keeps_both_roles_only_when_user_is_also_a_trainee(monkeypatch):
    user = make_user(1, "Иван Иванов", buddy_id=2, lead_id=3)
    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[user], [1, 2]])
    monkeypatch.setattr(handler, "session_factory", FakeSessionFactory(session))

    result = await handler.get_users()

    assert result[0]["role"] == "Стажёр / Куратор"


@pytest.mark.asyncio
async def test_get_users_hides_lead_only_user_and_uses_buddy_role(monkeypatch):
    # Иван (id=2) является бадди, хотя у него самого заполнен lead_id.
    # Мария (id=3) указана только в lead_id и не должна быть в выборе входа.
    ivan = make_user(2, "Иван Петров", lead_id=3)
    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[ivan], [2]])
    monkeypatch.setattr(handler, "session_factory", FakeSessionFactory(session))

    result = await handler.get_users()

    assert [user["name"] for user in result] == ["Иван Петров"]
    assert result[0]["role"] == "Куратор"


@pytest.mark.asyncio
async def test_get_users_builds_login_query_without_team_leads(monkeypatch):
    session = MagicMock()
    session.scalars = AsyncMock(side_effect=[[], []])
    monkeypatch.setattr(handler, "session_factory", FakeSessionFactory(session))

    await handler.get_users()

    users_query = session.scalars.await_args_list[0].args[0]
    curator_ids_query = session.scalars.await_args_list[1].args[0]
    users_sql = str(users_query.compile(dialect=postgresql.dialect())).upper()
    curator_sql = str(curator_ids_query.compile(dialect=postgresql.dialect())).upper()

    assert "FROM USERS" in users_sql
    assert "ORDER BY USERS.NAME" in users_sql
    assert "USERS.BUDDY_ID IS NOT NULL" in users_sql
    assert " OR " in users_sql
    assert "WHERE USERS.LEAD_ID" not in users_sql
    assert "SELECT USERS.BUDDY_ID" in users_sql
    assert "SELECT USERS.BUDDY_ID" in curator_sql
    assert "USERS.LEAD_ID" not in curator_sql
