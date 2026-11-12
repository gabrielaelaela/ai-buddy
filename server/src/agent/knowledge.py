
import json
import re
from pathlib import Path
from typing import Any


def _read_json(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []

    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    return data if isinstance(data, list) else []


def _clean_metadata(meta: dict[str, Any]) -> dict[str, Any]:
    """Chroma metadata supports scalar values."""
    cleaned = {}

    for key, value in meta.items():
        if value is None:
            continue

        if isinstance(value, (str, int, float, bool)):
            cleaned[key] = value
        else:
            cleaned[key] = json.dumps(value, ensure_ascii=False)

    return cleaned


def _text_chunks(text: str, max_chars: int = 1200) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()

    if not text:
        return []

    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks = []
    current = ""

    for sentence in sentences:
        if current and len(current) + len(sentence) + 1 > max_chars:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()

    if current:
        chunks.append(current)

    return chunks


def _load_source_catalog(base: Path) -> dict[str, dict[str, Any]]:
    """Загружает каталог документов и индексирует его по source_id."""
    catalog = {}

    for item in _read_json(base / "source_catalog.json"):
        source_id = item.get("source_id")

        if source_id:
            catalog[source_id] = item

    return catalog


def _get_source_info(
    meta: dict[str, Any],
    source_catalog: dict[str, dict[str, Any]],
    fallback_title: str = "Материал Avito",
    fallback_id: str = "",
) -> dict[str, str]:
    """Определяет название, ID и ссылку на источник."""

    document_id = meta.get("document_id", "")

    source_id = (
        meta.get("source_id")
        or document_id
        or meta.get("source_file")
        or meta.get("source_name")
        or meta.get("article_title")
        or meta.get("source_title")
        or meta.get("source_url")
        or fallback_id
    )

    catalog_item = (
        source_catalog.get(document_id, {})
        or source_catalog.get(source_id, {})
    )

    source_title = (
        catalog_item.get("title")
        or meta.get("source_title")
        or meta.get("article_title")
        or meta.get("source_name")
        or meta.get("source_file")
        or fallback_title
    )

    source_url = (
        meta.get("source_url")
        or catalog_item.get("url")
        or ""
    )

    return {
        "source_id": str(source_id),
        "source_title": str(source_title),
        "source_url": str(source_url),
    }


def load_documents(data_dir: str) -> list[dict[str, Any]]:
    base = Path(data_dir)
    docs: list[dict[str, Any]] = []

    source_catalog = _load_source_catalog(base)

    # Публичные материалы Avito.
    for item in _read_json(base / "avito_rag_chunks_v1.json"):
        meta = dict(item.get("metadata") or {})

        source_info = _get_source_info(
            meta,
            source_catalog,
            fallback_title="Материалы AvitoTech",
            fallback_id=item["chunk_id"],
        )

        meta.update({
            "source_type": meta.get("source_type", "avito_public"),
            **source_info,
        })

        docs.append({
            "id": item["chunk_id"],
            "text": item["text"],
            "metadata": _clean_metadata(meta),
        })

    # Публичные GitHub-фрагменты.
    for item in _read_json(base / "github_chunks.json"):
        document_id = item.get("document_id", "")

        source_meta = {
            "document_id": document_id,
            "source_title": item.get("source_title"),
            "source_url": item.get("source_url"),
        }

        source_info = _get_source_info(
            source_meta,
            source_catalog,
            fallback_title="Публичный материал GitHub",
            fallback_id=item["chunk_id"],
        )

        meta = {
            "source_type": "github_public_summary",
            **source_info,
            "document_id": document_id,
            "title": item.get("title", ""),
            "topic": item.get("topic", ""),
            "audience": item.get("audience", "trainee"),
            "content_type": item.get("content_type", "paraphrase"),
            "confidence": item.get("confidence", "source_summary"),
            "indexing_note": item.get("indexing_note", ""),
        }

        docs.append({
            "id": item["chunk_id"],
            "text": item["content"],
            "metadata": _clean_metadata(meta),
        })

    # Внутренний чек-лист стажёра.
    for item in _read_json(base / "checklist_items.json"):
        body = (
            f"Задача: {item.get('task') or ''}. "
            f"Детали: {item.get('details') or 'Не указаны.'}. "
            f"Период: {item.get('period') or 'Не указан'}. "
            f"Ответственная роль: "
            f"{item.get('responsible_role') or 'Не указана'}."
        )

        source_meta = {
            "source_id": "internship_checklist",
            "source_name": item.get("source_file", "Чек-лист стажёра.xlsx"),
        }

        source_info = _get_source_info(
            source_meta,
            source_catalog,
            fallback_title="Чек-лист стажёра",
            fallback_id="internship_checklist",
        )

        meta = {
            "source_type": "internal_checklist",
            **source_info,
            "title": item.get("task", "Пункт чек-листа"),
            "source_file": item.get(
                "source_file",
                "Чек-лист стажёра.xlsx"
            ),
            "source_sheet": item.get("source_sheet", ""),
            "source_row": item.get("source_row", 0),
            "period": item.get("period", ""),
            "responsible_role": item.get(
                "responsible_role",
                "trainee_or_unspecified"
            ),
            "needs_review": bool(item.get("needs_review", False)),
            "confidence": "internal_source",
        }

        docs.append({
            "id": f"checklist_{item['id']}",
            "text": body,
            "metadata": _clean_metadata(meta),
        })

    # Расшифровка выступления о дизайн-системе.
    transcript = base / "design_system_transcript.txt"

    if transcript.exists():
        raw = transcript.read_text(
            encoding="utf-8",
            errors="replace"
        )

        transcript_meta = {
            "source_id": "design_system_transcript",
            "source_title": "Выступление: как устроена дизайн-система в Авито",
            "source_url": "https://rutube.ru/video/6a203a00a9ef7cdd25d811a01cacd61b/",
        }

        source_info = _get_source_info(
            transcript_meta,
            source_catalog,
            fallback_title=(
                "Выступление: как устроена дизайн-система в Авито"
            ),
            fallback_id="design_system_transcript",
        )

        for i, chunk in enumerate(_text_chunks(raw), start=1):
            meta = {
                "source_type": "design_system_transcript",
                **source_info,
                "confidence": "asr_transcript",
                "content_type": "transcript",
                "source_file": "design_system_transcript.txt",
            }

            docs.append({
                "id": f"design_talk_{i}",
                "text": chunk,
                "metadata": _clean_metadata(meta),
            })

    # Убираем повторяющиеся ID фрагментов.
    unique = {}

    for doc in docs:
        if doc["text"].strip():
            unique[doc["id"]] = doc

    return list(unique.values())
