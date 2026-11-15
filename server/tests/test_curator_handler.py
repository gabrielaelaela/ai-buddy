from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

import src.handlers.curator as handler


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


@pytest.mark.asyncio
async def test_team_lead_without_buddy_assignment_cannot_open_curator_dashboard(monkeypatch):
    session = MagicMock()
    session.scalars = AsyncMock(return_value=[])
    monkeypatch.setattr(handler, "session_factory", FakeSessionFactory(session))

    with pytest.raises(HTTPException) as error:
        await handler.get_dashboard(curator_id=3)

    assert error.value.status_code == 403
    assert session.scalars.await_count == 1


def test_curator_dashboard_has_no_decision_endpoint():
    paths = {route.path for route in handler.router.routes}
    assert "/api/curator/dashboard" in paths
    assert not any(path.endswith("/decision") for path in paths)
