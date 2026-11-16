
from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import URL

from src import database


def test_database_url_uses_environment_variables(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "test_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_password")
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    monkeypatch.setenv("POSTGRES_DB", "test_db")

    url = database.database_url()

    assert isinstance(url, URL)
    assert url.drivername == "postgresql+psycopg"
    assert url.username == "test_user"
    assert url.password == "test_password"
    assert url.host == "db"
    assert url.port == 5433
    assert url.database == "test_db"


def test_database_url_uses_default_host_and_port(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "test_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_password")
    monkeypatch.setenv("POSTGRES_DB", "test_db")

    monkeypatch.delenv("POSTGRES_HOST", raising=False)
    monkeypatch.delenv("POSTGRES_PORT", raising=False)

    url = database.database_url()

    assert url.host == "localhost"
    assert url.port == 5432


@pytest.mark.parametrize(
    "missing_variable",
    ["POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"],
)
def test_database_url_raises_error_when_required_variable_is_missing(
    monkeypatch,
    missing_variable,
):
    monkeypatch.setenv("POSTGRES_USER", "test_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_password")
    monkeypatch.setenv("POSTGRES_DB", "test_db")

    monkeypatch.delenv(missing_variable, raising=False)

    with pytest.raises(KeyError, match=missing_variable):
        database.database_url()


def test_database_url_raises_error_for_invalid_port(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "test_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_password")
    monkeypatch.setenv("POSTGRES_DB", "test_db")
    monkeypatch.setenv("POSTGRES_PORT", "invalid")

    with pytest.raises(ValueError):
        database.database_url()


def test_create_database_engine(monkeypatch):
    expected_url = URL.create(
        "postgresql+psycopg",
        username="test_user",
        password="test_password",
        host="localhost",
        port=5432,
        database="test_db",
    )
    expected_engine = MagicMock()
    captured = {}

    monkeypatch.setattr(
        database,
        "database_url",
        lambda: expected_url,
    )

    def fake_create_async_engine(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return expected_engine

    monkeypatch.setattr(
        database,
        "create_async_engine",
        fake_create_async_engine,
    )

    engine = database.create_database_engine()

    assert engine is expected_engine
    assert captured["url"] == expected_url
    assert captured["kwargs"] == {"pool_pre_ping": True}


class FakeSession:
    pass


class FakeSessionContext:
    def __init__(self, session):
        self.session = session
        self.entered = False
        self.exited = False

    async def __aenter__(self):
        self.entered = True
        return self.session

    async def __aexit__(self, exc_type, exc_value, traceback):
        self.exited = True
        return False


@pytest.mark.asyncio
async def test_get_session_yields_session_and_closes_context():
    session = FakeSession()
    context = FakeSessionContext(session)

    class FakeSessionFactory:
        def __call__(self):
            return context

    request = MagicMock()
    request.app.state.session_factory = FakeSessionFactory()

    generator = database.get_session(request)

    yielded_session = await anext(generator)

    assert yielded_session is session
    assert context.entered is True
    assert context.exited is False

    with pytest.raises(StopAsyncIteration):
        await anext(generator)

    assert context.exited is True


@pytest.mark.asyncio
async def test_get_session_closes_context_after_exception():
    session = FakeSession()
    context = FakeSessionContext(session)

    class FakeSessionFactory:
        def __call__(self):
            return context

    request = MagicMock()
    request.app.state.session_factory = FakeSessionFactory()

    generator = database.get_session(request)

    assert await anext(generator) is session

    with pytest.raises(RuntimeError, match="Test error"):
        await generator.athrow(RuntimeError("Test error"))

    assert context.exited is True
