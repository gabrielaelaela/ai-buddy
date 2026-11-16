
import pytest

from src import main


class FakeAsyncContext:
    """Imitates an asynchronous context manager."""

    def __init__(self, value):
        self.value = value

    async def __aenter__(self):
        return self.value

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class FakeConnection:
    def __init__(self):
        self.create_all_callback = None
        self.executed_statement = None

    async def run_sync(self, callback):
        self.create_all_callback = callback

    async def execute(self, statement):
        self.executed_statement = statement


class FakeEngine:
    def __init__(self):
        self.connection = FakeConnection()
        self.dispose_called = False

    def begin(self):
        return FakeAsyncContext(self.connection)

    async def dispose(self):
        self.dispose_called = True


class FakeSessionFactory:
    def __init__(self):
        self.session = object()

    def begin(self):
        return FakeAsyncContext(self.session)


@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "status": "Time Off Service is running"
    }


@pytest.mark.asyncio
async def test_lifespan_initializes_database_and_seeds_users(monkeypatch):
    engine = FakeEngine()
    session_factory = FakeSessionFactory()
    users = [{"user_id": 1, "name": "Test User"}]

    seeded_data = {}

    monkeypatch.setattr(
        main,
        "create_database_engine",
        lambda: engine,
    )

    monkeypatch.setattr(
        main,
        "async_sessionmaker",
        lambda *args, **kwargs: session_factory,
    )

    monkeypatch.setattr(
        main,
        "read_users",
        lambda: users,
    )

    async def fake_seed_users(session, data):
        seeded_data["session"] = session
        seeded_data["users"] = data

    monkeypatch.setattr(
        main,
        "seed_users",
        fake_seed_users,
    )

    async with main.lifespan(main.app):
        assert main.app.state.session_factory is session_factory

    assert engine.connection.create_all_callback == main.Base.metadata.create_all

    assert "ALTER TABLE users ADD COLUMN IF NOT EXISTS buddy_id BIGINT" in str(
        engine.connection.executed_statement
    )

    assert seeded_data["session"] is session_factory.session
    assert seeded_data["users"] == users

    assert engine.dispose_called


@pytest.mark.asyncio
async def test_lifespan_disposes_engine_when_seeding_fails(monkeypatch):
    engine = FakeEngine()
    session_factory = FakeSessionFactory()

    monkeypatch.setattr(
        main,
        "create_database_engine",
        lambda: engine,
    )

    monkeypatch.setattr(
        main,
        "async_sessionmaker",
        lambda *args, **kwargs: session_factory,
    )

    monkeypatch.setattr(
        main,
        "read_users",
        lambda: [],
    )

    async def fake_seed_users(session, data):
        raise RuntimeError("Seed failed")

    monkeypatch.setattr(
        main,
        "seed_users",
        fake_seed_users,
    )

    with pytest.raises(RuntimeError, match="Seed failed"):
        async with main.lifespan(main.app):
            pass

    assert engine.dispose_called
