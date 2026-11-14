
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.models import User
from src.repositories.users import create_user, get_user_by_id


@pytest.mark.asyncio
async def test_create_user_with_all_fields():
    """Создаёт пользователя со всеми переданными полями."""
    session = MagicMock()
    session.flush = AsyncMock()

    result = await create_user(
        session,
        name="Иван Иванов",
        position="Разработчик",
        department="Backend",
        team="Platform",
        buddy_id=2,
        lead_id=3,
    )

    assert isinstance(result, User)
    assert result.name == "Иван Иванов"
    assert result.position == "Разработчик"
    assert result.department == "Backend"
    assert result.team == "Platform"
    assert result.buddy_id == 2
    assert result.lead_id == 3

    session.add.assert_called_once_with(result)
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_user_with_optional_fields_defaults():
    """Создаёт пользователя без необязательных полей."""
    session = MagicMock()
    session.flush = AsyncMock()

    result = await create_user(
        session,
        name="Анна",
        position="Тестировщик",
        department="QA",
    )

    assert result.team is None
    assert result.buddy_id is None
    assert result.lead_id is None

    session.add.assert_called_once_with(result)
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", ""),
        ("name", "   "),
        ("position", ""),
        ("position", "   "),
        ("department", ""),
        ("department", "   "),
    ],
)
async def test_create_user_rejects_blank_required_fields(field, value):
    """Не создаёт пользователя, если обязательное поле пустое."""
    session = MagicMock()
    session.flush = AsyncMock()

    fields = {
        "name": "Иван",
        "position": "Разработчик",
        "department": "Backend",
    }
    fields[field] = value

    with pytest.raises(ValueError, match=f"{field} must not be blank"):
        await create_user(session, **fields)

    session.add.assert_not_called()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_user_propagates_flush_error():
    """Передаёт ошибку базы данных вызывающему коду."""
    session = MagicMock()
    session.flush = AsyncMock(side_effect=RuntimeError("Database error"))

    with pytest.raises(RuntimeError, match="Database error"):
        await create_user(
            session,
            name="Иван",
            position="Разработчик",
            department="Backend",
        )

    session.add.assert_called_once()
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_user_by_id_returns_user():
    """Возвращает пользователя по его ID."""
    user = SimpleNamespace(user_id=10, name="Иван")

    session = MagicMock()
    session.get = AsyncMock(return_value=user)

    result = await get_user_by_id(session, user_id=10)

    assert result is user
    session.get.assert_awaited_once_with(User, 10)


@pytest.mark.asyncio
async def test_get_user_by_id_returns_none_when_not_found():
    """Возвращает None, если пользователя с таким ID нет."""
    session = MagicMock()
    session.get = AsyncMock(return_value=None)

    result = await get_user_by_id(session, user_id=999)

    assert result is None
    session.get.assert_awaited_once_with(User, 999)
