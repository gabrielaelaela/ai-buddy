
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import src.services.checklists as service


class FakeAsyncContextManager:
    """Имитирует асинхронный контекстный менеджер сессии."""

    def __init__(self, session):
        self.session = session

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class FakeSessionFactory:
    """Имитирует session_factory и session_factory.begin()."""

    def __init__(self, session):
        self.session = session

    def __call__(self):
        return FakeAsyncContextManager(self.session)

    def begin(self):
        return FakeAsyncContextManager(self.session)


@pytest.fixture
def mock_session_factory(monkeypatch):
    session = MagicMock()
    factory = FakeSessionFactory(session)

    monkeypatch.setattr(service, "session_factory", factory)

    return session


@pytest.mark.asyncio
async def test_get_user_checklists_returns_empty_list(mock_session_factory, monkeypatch):
    get_assigned = AsyncMock(return_value=[])

    monkeypatch.setattr(service, "get_assigned_checklists", get_assigned)

    result = await service.get_user_checklists(user_id=1)

    assert result == []
    get_assigned.assert_awaited_once_with(mock_session_factory, user_id=1)


@pytest.mark.asyncio
async def test_get_user_checklists_returns_checklist_with_steps(
    mock_session_factory, monkeypatch
):
    checklist = SimpleNamespace(
        checklist_id=10,
        name="Адаптация",
        icon_path="/icons/start.svg",
    )

    step = SimpleNamespace(
        step_id=101,
        name="Изучить документацию",
        description="Прочитать основные материалы",
        duration_value=5,
        duration_unit="day",
    )

    assigned_at = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)

    get_assigned = AsyncMock(
        return_value=[
            (checklist, step, "completed", assigned_at),
            (checklist, step, "not_started", assigned_at),
        ]
    )

    monkeypatch.setattr(service, "get_assigned_checklists", get_assigned)

    result = await service.get_user_checklists(user_id=1)

    assert len(result) == 1

    item = result[0]

    assert item["id"] == "10"
    assert item["title"] == "Адаптация"
    assert item["icon"] == "/icons/start.svg"
    assert item["total"] == 2
    assert item["completed"] == 1
    assert item["percent"] == 50

    assert item["steps"][0] == {
        "id": "101",
        "title": "Изучить документацию",
        "description": "Прочитать основные материалы",
        "deadline": "2026-01-15",
        "status": "completed",
    }


@pytest.mark.asyncio
async def test_get_user_checklists_uses_default_status(
    mock_session_factory, monkeypatch
):
    checklist = SimpleNamespace(
        checklist_id=20,
        name="Обучение",
        icon_path=None,
    )

    step = SimpleNamespace(
        step_id=201,
        name="Пройти курс",
        description="",
        duration_value=1,
        duration_unit="week",
    )

    assigned_at = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)

    get_assigned = AsyncMock(
        return_value=[(checklist, step, None, assigned_at)]
    )

    monkeypatch.setattr(service, "get_assigned_checklists", get_assigned)

    result = await service.get_user_checklists(user_id=2)

    assert result[0]["steps"][0]["status"] == "not_started"
    assert result[0]["steps"][0]["deadline"] == "2026-01-17"
    assert result[0]["completed"] == 0
    assert result[0]["percent"] == 0


@pytest.mark.asyncio
async def test_get_user_checklists_handles_checklist_without_steps(
    mock_session_factory, monkeypatch
):
    checklist = SimpleNamespace(
        checklist_id=30,
        name="Пустой чек-лист",
        icon_path=None,
    )

    get_assigned = AsyncMock(
        return_value=[(checklist, None, None, None)]
    )

    monkeypatch.setattr(service, "get_assigned_checklists", get_assigned)

    result = await service.get_user_checklists(user_id=3)

    assert len(result) == 1
    assert result[0]["steps"] == []
    assert result[0]["total"] == 0
    assert result[0]["completed"] == 0
    assert result[0]["percent"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("completed", "expected_status", "expected_completed_at"),
    [
        (True, "completed", True),
        (False, "not_started", False),
    ],
)
async def test_set_user_step_completion(
    mock_session_factory,
    monkeypatch,
    completed,
    expected_status,
    expected_completed_at,
):
    step = SimpleNamespace(step_id=101)

    get_step = AsyncMock(return_value=step)
    upsert = AsyncMock()

    monkeypatch.setattr(service, "get_assigned_step", get_step)
    monkeypatch.setattr(service, "upsert_step_progress", upsert)

    result = await service.set_user_step_completion(
        user_id=1,
        step_id=101,
        completed=completed,
    )

    assert result == {
        "id": "101",
        "status": expected_status,
    }

    get_step.assert_awaited_once_with(
        mock_session_factory,
        user_id=1,
        step_id=101,
    )

    upsert.assert_awaited_once()

    call_kwargs = upsert.await_args.kwargs

    assert call_kwargs["user_id"] == 1
    assert call_kwargs["step_id"] == 101
    assert call_kwargs["status"] == expected_status

    if expected_completed_at:
        assert isinstance(call_kwargs["completed_at"], datetime)
        assert call_kwargs["completed_at"].tzinfo is not None
    else:
        assert call_kwargs["completed_at"] is None


@pytest.mark.asyncio
async def test_set_user_step_completion_raises_when_step_not_assigned(
    mock_session_factory, monkeypatch
):
    get_step = AsyncMock(return_value=None)
    upsert = AsyncMock()

    monkeypatch.setattr(service, "get_assigned_step", get_step)
    monkeypatch.setattr(service, "upsert_step_progress", upsert)

    with pytest.raises(
        service.AssignedStepNotFoundError,
        match="Assigned step not found",
    ):
        await service.set_user_step_completion(
            user_id=1,
            step_id=999,
            completed=True,
        )

    upsert.assert_not_awaited()
