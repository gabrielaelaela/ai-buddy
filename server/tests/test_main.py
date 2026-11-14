
import sys
from types import ModuleType
from unittest.mock import AsyncMock, patch

import pytest

import src.main as main


@pytest.fixture
def fake_rag(monkeypatch):
    """Подменяет RAG, чтобы не подключать Gemini и ChromaDB."""
    rag_module = ModuleType("src.agent.rag")
    rag_module.reindex = AsyncMock(return_value=10)

    monkeypatch.setitem(
        sys.modules,
        "src.agent.rag",
        rag_module,
    )

    return rag_module


@pytest.fixture
def dispose_mock():
    """Подменяет dispose на уровне класса AsyncEngine."""
    with patch.object(
        type(main.engine),
        "dispose",
        new_callable=AsyncMock,
    ) as mock:
        yield mock


@pytest.mark.asyncio
async def test_lifespan_success(
    monkeypatch,
    fake_rag,
    dispose_mock,
):
    seed_mock = AsyncMock()
    monkeypatch.setattr(main, "seed_demo_data", seed_mock)

    async with main.lifespan(main.app):
        seed_mock.assert_awaited_once()
        fake_rag.reindex.assert_awaited_once()

    dispose_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_lifespan_reindex_error(
    monkeypatch,
    fake_rag,
    dispose_mock,
    caplog,
):
    seed_mock = AsyncMock()
    fake_rag.reindex.side_effect = RuntimeError("Index error")

    monkeypatch.setattr(main, "seed_demo_data", seed_mock)

    async with main.lifespan(main.app):
        seed_mock.assert_awaited_once()
        fake_rag.reindex.assert_awaited_once()

    dispose_mock.assert_awaited_once()

    assert "Не удалось проиндексировать базу знаний" in caplog.text


@pytest.mark.asyncio
async def test_lifespan_seed_error(
    monkeypatch,
    dispose_mock,
):
    seed_mock = AsyncMock(
        side_effect=RuntimeError("Seed error")
    )
    monkeypatch.setattr(main, "seed_demo_data", seed_mock)

    with pytest.raises(RuntimeError, match="Seed error"):
        async with main.lifespan(main.app):
            pass

    seed_mock.assert_awaited_once()
    dispose_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_lifespan_disposes_engine_after_exit(
    monkeypatch,
    fake_rag,
    dispose_mock,
):
    monkeypatch.setattr(
        main,
        "seed_demo_data",
        AsyncMock(),
    )

    async with main.lifespan(main.app):
        dispose_mock.assert_not_awaited()

    dispose_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_health_check():
    result = await main.health_check()

    assert result == {
        "status": "Server is running"
    }


def is_router_registered(expected_router):
    """Проверяет подключение роутера в разных версиях FastAPI."""
    for route in main.app.router.routes:
        if route is expected_router:
            return True

        if getattr(route, "original_router", None) is expected_router:
            return True

        if getattr(route, "router", None) is expected_router:
            return True

    return False


def test_websocket_router_registered():
    assert is_router_registered(main.websocket_router)


def test_checklists_router_registered():
    assert is_router_registered(main.checklists_router)


def test_users_router_registered():
    assert is_router_registered(main.users_router)


def test_cors_middleware_configuration():
    cors_middleware = next(
        middleware
        for middleware in main.app.user_middleware
        if middleware.cls.__name__ == "CORSMiddleware"
    )

    options = cors_middleware.kwargs

    assert "http://localhost:8080" in options["allow_origins"]
    assert "http://127.0.0.1:8080" in options["allow_origins"]
    assert options["allow_credentials"] is True
    assert options["allow_methods"] == ["*"]
    assert options["allow_headers"] == ["*"]
    assert options["allow_origin_regex"]
