
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_ROOT = PROJECT_DIR / "data"


def resolve_path(value: str, default: Path) -> str:
    path = Path(value) if value else default

    if not path.is_absolute():
        path = PROJECT_DIR / path

    return str(path.resolve())


GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

CHAT_MODEL = os.getenv(
    "LLM_MODEL",
    "gemini-3.5-flash-lite"
)

EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "gemini-embedding-001"
)

CHROMA_PATH = resolve_path(
    os.getenv("CHROMA_PATH", ""),
    DATA_ROOT / "chroma_db"
)

DATA_DIR = resolve_path(
    os.getenv("DATA_DIR", ""),
    DATA_ROOT / "knowledge"
)

TOP_K = int(os.getenv("TOP_K", "5"))

MIN_RELEVANCE_DISTANCE = float(
    os.getenv("MIN_RELEVANCE_DISTANCE", "1.25")
)

PROMPT_PATH = resolve_path(
    os.getenv("PROMPT_PATH", ""),
    PROJECT_DIR / "src" / "prompts" / "system_prompt.txt"
)

OPENAI_API_KEY = GEMINI_API_KEY
