
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from src.repositories.checklists import (
    get_assigned_checklists,
    get_assigned_step,
    upsert_step_progress,
)


@pytest.mark.asyncio
async def test_get_assigned_checklists_returns_rows():
    """Возвращает назначенные чек-листы вместе с шагами и прогрессом."""
    checklist = SimpleNamespace(checklist_id=1, name="Адаптация")
    step = SimpleNamespace(step_id=10, name="Изучить документацию")
    assigned_at = datetime(2026, 1, 10, tzinfo=timezone.utc)

    rows = [
        (checklist, step, "completed", assigned_at),
    ]

    session = MagicMock()
    session.execute = AsyncMock(return_value=rows)

    result = await get_assigned_checklists(session, user_id=5)

    assert result == rows
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_assigned_checklists_returns_empty_list():
    """Возвращает пустой список, если у пользователя нет назначений."""
    session = MagicMock()
    session.execute = AsyncMock(return_value=[])

    result = await get_assigned_checklists(session, user_id=5)

    assert result == []
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_assigned_checklists_builds_correct_query():
    """Проверяет JOIN, фильтрацию по пользователю и сортировку."""
    session = MagicMock()
    session.execute = AsyncMock(return_value=[])

    await get_assigned_checklists(session, user_id=5)

    statement = session.execute.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled).upper()

    assert "JOIN USER_CHECKLISTS" in sql
    assert "LEFT OUTER JOIN CHECKLIST_STEPS" in sql
    assert "LEFT OUTER JOIN USER_STEP_PROGRESS" in sql
    assert "WHERE" in sql
    assert "ORDER BY" in sql

    assert 5 in compiled.params.values()


@pytest.mark.asyncio
async def test_get_assigned_step_returns_step():
    """Возвращает шаг, если он назначен пользователю."""
    step = SimpleNamespace(step_id=10, name="Изучить документацию")

    session = MagicMock()
    session.scalar = AsyncMock(return_value=step)

    result = await get_assigned_step(
        session,
        user_id=5,
        step_id=10,
    )

    assert result is step
    session.scalar.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_assigned_step_returns_none_when_not_assigned():
    """Возвращает None, если шаг не найден среди назначенных."""
    session = MagicMock()
    session.scalar = AsyncMock(return_value=None)

    result = await get_assigned_step(
        session,
        user_id=5,
        step_id=999,
    )

    assert result is None
    session.scalar.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_assigned_step_builds_query_with_user_and_step_filters():
    """Проверяет, что запрос ограничен нужным пользователем и шагом."""
    session = MagicMock()
    session.scalar = AsyncMock(return_value=None)

    await get_assigned_step(
        session,
        user_id=5,
        step_id=10,
    )

    statement = session.scalar.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled).upper()

    assert "JOIN USER_CHECKLISTS" in sql
    assert "WHERE" in sql
    assert "STEP_ID" in sql
    assert "USER_ID" in sql

    assert 5 in compiled.params.values()
    assert 10 in compiled.params.values()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "completed_at"),
    [
        ("completed", datetime(2026, 1, 15, tzinfo=timezone.utc)),
        ("not_started", None),
    ],
)
async def test_upsert_step_progress(status, completed_at):
    """Создаёт или обновляет прогресс пользователя."""
    session = MagicMock()
    session.execute = AsyncMock()

    await upsert_step_progress(
        session,
        user_id=5,
        step_id=10,
        status=status,
        completed_at=completed_at,
    )

    session.execute.assert_awaited_once()

    statement = session.execute.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled).upper()

    assert "INSERT INTO USER_STEP_PROGRESS" in sql
    assert "ON CONFLICT" in sql
    assert "DO UPDATE SET" in sql

    assert compiled.params["user_id"] == 5
    assert compiled.params["step_id"] == 10
    assert compiled.params["status"] == status
    assert compiled.params["completed_at"] == completed_at
