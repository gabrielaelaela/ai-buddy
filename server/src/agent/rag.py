
from pathlib import Path
import chromadb
from openai import OpenAI
import time

from .config import (
    GEMINI_API_KEY,
    CHAT_MODEL,
    EMBEDDING_MODEL,
    CHROMA_PATH,
    TOP_K,
    MIN_RELEVANCE_DISTANCE,
    DATA_DIR,
    PROMPT_PATH,
)

from .knowledge import load_documents


if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY не задан в файле .env")


client = OpenAI(
    api_key=GEMINI_API_KEY,
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
)

chroma = chromadb.PersistentClient(path=CHROMA_PATH)

collection = chroma.get_or_create_collection(
    name="avito_buddy_knowledge",
    metadata={"hnsw:space": "cosine"}
)


def embed(texts: list[str]) -> list[list[float]]:
    response = client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=texts
    )
    return [item.embedding for item in response.data]



def reindex() -> int:
    docs = load_documents(DATA_DIR)

    if not docs:
        raise RuntimeError(
            f"В {DATA_DIR} не найдено документов для индексации"
        )

    # Получаем уже существующие документы из ChromaDB.
    existing = collection.get(
        include=["documents", "metadatas"]
    )

    existing_docs = {
        doc_id: {
            "text": text,
            "metadata": metadata
        }
        for doc_id, text, metadata in zip(
            existing["ids"],
            existing["documents"],
            existing["metadatas"]
        )
    }

    # Определяем новые и изменённые chunks.
    changed_docs = []

    for doc in docs:
        old = existing_docs.get(doc["id"])

        if (
            old is None
            or old["text"] != doc["text"]
            or old["metadata"] != doc["metadata"]
        ):
            changed_docs.append(doc)

    print(f"Всего chunks: {len(docs)}")
    print(f"Уже актуальны: {len(docs) - len(changed_docs)}")
    print(f"Требуют индексации: {len(changed_docs)}")

    batch_size = 20

    # Индексируем только новые и изменённые chunks.
    for start in range(0, len(changed_docs), batch_size):
        batch = changed_docs[start:start + batch_size]

        print(
            f"Обрабатываю chunks "
            f"{start + 1}–{start + len(batch)} "
            f"из {len(changed_docs)}"
        )

        vectors = embed([doc["text"] for doc in batch])

        collection.upsert(
            ids=[doc["id"] for doc in batch],
            documents=[doc["text"] for doc in batch],
            metadatas=[doc["metadata"] for doc in batch],
            embeddings=vectors,
        )

        if start + batch_size < len(changed_docs):
            time.sleep(12)

    # Удаляем chunks, которых больше нет в исходных документах.
    current_ids = {doc["id"] for doc in docs}

    stale_ids = [
        doc_id
        for doc_id in existing["ids"]
        if doc_id not in current_ids
    ]

    if stale_ids:
        collection.delete(ids=stale_ids)

    print("Индексация завершена.")

    return len(docs)



def retrieve(question: str, top_k: int = TOP_K) -> list[dict]:
    if collection.count() == 0:
        raise RuntimeError(
            "База знаний пуста. Сначала выполните python -m app.build_index"
        )

    vector = embed([question])[0]

    result = collection.query(
        query_embeddings=[vector],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )

    found = []

    for doc, meta, distance in zip(
        result["documents"][0],
        result["metadatas"][0],
        result["distances"][0]
    ):
        if distance <= MIN_RELEVANCE_DISTANCE:
            found.append({
                "text": doc,
                "metadata": meta,
                "distance": distance
            })

    return found


def _collect_sources(chunks: list[dict]) -> list[dict]:
    """Собирает уникальные документы из найденных фрагментов."""
    sources = {}

    for chunk in chunks:
        meta = chunk["metadata"]

        source_id = meta.get("source_id")

        if not source_id:
            # Не пытаемся объединять неизвестные источники.
            continue

        if source_id in sources:
            continue

        title = meta.get("source_title")

        if not title:
            continue

        sources[source_id] = {
            "title": title,
            "url": meta.get("source_url", ""),
            "source_type": meta.get("source_type", "unknown"),
        }

    return list(sources.values())


def answer(question: str) -> dict:
    chunks = retrieve(question)

    if not chunks:
        return {
            "answer": (
                "Я не нашёл в доступных материалах достаточно информации, "
                "чтобы уверенно ответить. Лучше уточнить это у бадди "
                "или наставника."
            ),
            "sources": []
        }

    context_parts = []

    for i, chunk in enumerate(chunks, start=1):
        meta = chunk["metadata"]

        context_parts.append(
            f"[Фрагмент {i}]\n"
            f"Тип источника: {meta.get('source_type', 'не указан')}\n"
            f"Название документа: "
            f"{meta.get('source_title', 'не указано')}\n"
            f"Ссылка на источник: "
            f"{meta.get('source_url') or 'ссылка отсутствует'}\n"
            f"Тема фрагмента: {meta.get('title', 'не указана')}\n"
            f"Роль: {meta.get('responsible_role', 'не указана')}\n"
            f"Требует проверки: {meta.get('needs_review', False)}\n"
            f"Уверенность/тип данных: "
            f"{meta.get('confidence', 'не указано')}\n"
            f"Содержание: {chunk['text']}"
        )

    system_template = Path(PROMPT_PATH).read_text(encoding="utf-8")

    system_prompt = system_template.replace(
        "{context}",
        "\n\n---\n\n".join(context_parts)
    )

    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ],
        temperature=0.2,
    )

    return {
        "answer": (
            response.choices[0].message.content
            or "Не получилось сформировать ответ."
        ),
        "sources": _collect_sources(chunks)
    }
