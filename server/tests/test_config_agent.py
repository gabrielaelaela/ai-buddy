
import importlib
from pathlib import Path

import pytest

from src.agent import config


@pytest.fixture(autouse=True)
def restore_config(monkeypatch):
    yield
    monkeypatch.undo()
    importlib.reload(config)


def test_project_directories():
    expected_project_dir = Path(config.__file__).resolve().parents[2]

    assert config.PROJECT_DIR == expected_project_dir
    assert config.DATA_ROOT == expected_project_dir / "data"


def test_resolve_path_absolute():
    path = Path("C:/test_data").resolve()

    result = config.resolve_path(str(path), Path("default"))

    assert result == str(path)


def test_resolve_path_relative():
    result = config.resolve_path("data/test", Path("default"))

    expected = (config.PROJECT_DIR / "data/test").resolve()

    assert result == str(expected)


def test_resolve_path_empty_value():
    default = Path("data/default")

    result = config.resolve_path("", default)

    expected = (config.PROJECT_DIR / default).resolve()

    assert result == str(expected)



def test_default_configuration(monkeypatch):
    # Удаляем переменные, чтобы load_dotenv не загрузил значения из .env
    # и os.getenv использовал значения по умолчанию.
    env_vars = [
        "GEMINI_API_KEY",
        "LLM_MODEL",
        "EMBEDDING_MODEL",
        "CHROMA_PATH",
        "DATA_DIR",
        "TOP_K",
        "MIN_RELEVANCE_DISTANCE",
        "PROMPT_PATH",
    ]

    for var in env_vars:
        monkeypatch.setenv(var, "")

    # Числовые настройки должны отсутствовать, а не быть пустыми.
    monkeypatch.delenv("TOP_K", raising=False)
    monkeypatch.delenv("MIN_RELEVANCE_DISTANCE", raising=False)

    # Настройки с непустыми значениями по умолчанию
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)

    importlib.reload(config)

    assert config.GEMINI_API_KEY == ""
    assert config.CHAT_MODEL == "gemini-3.5-flash-lite"
    assert config.EMBEDDING_MODEL == "gemini-embedding-001"

    assert config.CHROMA_PATH == str(
        (config.DATA_ROOT / "chroma_db").resolve()
    )

    assert config.DATA_DIR == str(
        (config.DATA_ROOT / "knowledge").resolve()
    )

    assert config.TOP_K == 5
    assert config.MIN_RELEVANCE_DISTANCE == 1.25

    assert config.PROMPT_PATH == str(
        (
            config.PROJECT_DIR
            / "src"
            / "prompts"
            / "system_prompt.txt"
        ).resolve()
    )

    assert config.OPENAI_API_KEY == ""


def test_environment_configuration(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key")
    monkeypatch.setenv("LLM_MODEL", "test-chat-model")
    monkeypatch.setenv("EMBEDDING_MODEL", "test-embedding")
    monkeypatch.setenv("TOP_K", "10")
    monkeypatch.setenv("MIN_RELEVANCE_DISTANCE", "0.75")

    importlib.reload(config)

    assert config.GEMINI_API_KEY == "test-api-key"
    assert config.OPENAI_API_KEY == "test-api-key"
    assert config.CHAT_MODEL == "test-chat-model"
    assert config.EMBEDDING_MODEL == "test-embedding"
    assert config.TOP_K == 10
    assert config.MIN_RELEVANCE_DISTANCE == 0.75


def test_custom_paths_from_environment(monkeypatch):
    monkeypatch.setenv("CHROMA_PATH", "custom/chroma")
    monkeypatch.setenv("DATA_DIR", "custom/data")
    monkeypatch.setenv("PROMPT_PATH", "custom/prompt.txt")

    importlib.reload(config)

    assert config.CHROMA_PATH == str(
        (config.PROJECT_DIR / "custom/chroma").resolve()
    )

    assert config.DATA_DIR == str(
        (config.PROJECT_DIR / "custom/data").resolve()
    )

    assert config.PROMPT_PATH == str(
        (config.PROJECT_DIR / "custom/prompt.txt").resolve()
    )


def test_invalid_top_k(monkeypatch):
    monkeypatch.setenv("TOP_K", "invalid")

    with pytest.raises(ValueError):
        importlib.reload(config)


def test_invalid_relevance_distance(monkeypatch):
    monkeypatch.setenv("MIN_RELEVANCE_DISTANCE", "invalid")

    with pytest.raises(ValueError):
        importlib.reload(config)


def test_api_key_missing(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")

    importlib.reload(config)

    assert config.GEMINI_API_KEY == ""
    assert config.OPENAI_API_KEY == ""
