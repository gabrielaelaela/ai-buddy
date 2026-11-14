
import pytest

from src.agent import build_index


@pytest.mark.asyncio
async def test_main_success(monkeypatch, capsys):
    async def mock_reindex():
        return 10

    close_called = False

    async def mock_close():
        nonlocal close_called
        close_called = True

    monkeypatch.setattr(build_index, "reindex", mock_reindex)
    monkeypatch.setattr(build_index.client, "close", mock_close)

    await build_index.main()

    captured = capsys.readouterr()

    assert captured.out == (
        "Готово: в векторную базу добавлено 10 фрагментов.\n"
    )
    assert close_called is True


@pytest.mark.asyncio
async def test_main_reindex_error(monkeypatch):
    async def mock_reindex():
        raise RuntimeError("Reindex failed")

    close_called = False

    async def mock_close():
        nonlocal close_called
        close_called = True

    monkeypatch.setattr(build_index, "reindex", mock_reindex)
    monkeypatch.setattr(build_index.client, "close", mock_close)

    with pytest.raises(RuntimeError, match="Reindex failed"):
        await build_index.main()

    assert close_called is True


@pytest.mark.asyncio
async def test_main_close_error(monkeypatch):
    async def mock_reindex():
        return 5

    async def mock_close():
        raise RuntimeError("Close failed")

    monkeypatch.setattr(build_index, "reindex", mock_reindex)
    monkeypatch.setattr(build_index.client, "close", mock_close)

    with pytest.raises(RuntimeError, match="Close failed"):
        await build_index.main()




def test_script_execution(monkeypatch):
    import asyncio
    import runpy
    import sys

    run_called = False

    def mock_run(coro):
        nonlocal run_called
        run_called = True
        coro.close()

    monkeypatch.setattr(asyncio, "run", mock_run)

    # Удаляем ранее импортированный модуль
    monkeypatch.delitem(
        sys.modules,
        "src.agent.build_index",
        raising=False,
    )

    runpy.run_module(
        "src.agent.build_index",
        run_name="__main__",
    )

    assert run_called is True

