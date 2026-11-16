
from pathlib import Path
import asyncio
import json
import logging
import chromadb
from openai import AsyncOpenAI, OpenAIError, LengthFinishReasonError, ContentFilterFinishReasonError
from pydantic import BaseModel, ConfigDict, Field, ValidationError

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
from .tools import TOOLS, execute_tool
from .time_off import today_moscow

logger = logging.getLogger(__name__)


class GroundedAnswer(BaseModel):
    # Модель возвращает ответ и ID использованных источников.
    model_config = ConfigDict(extra="forbid", strict=True)

    answer: str = Field(min_length=1)
    used_chunk_ids: list[str]


if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY не задан в файле .env")


client = AsyncOpenAI(
    api_key=GEMINI_API_KEY,
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
)

chroma = chromadb.PersistentClient(path=CHROMA_PATH)

collection = chroma.get_or_create_collection(
    name="avito_buddy_knowledge",
    metadata={"hnsw:space": "cosine"}
)


async def embed(texts: list[str]) -> list[list[float]]:
    response = await client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=texts
    )
    return [item.embedding for item in response.data]



async def reindex() -> int:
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

        vectors = await embed([doc["text"] for doc in batch])

        collection.upsert(
            ids=[doc["id"] for doc in batch],
            documents=[doc["text"] for doc in batch],
            metadatas=[doc["metadata"] for doc in batch],
            embeddings=vectors,
        )

        if start + batch_size < len(changed_docs):
            await asyncio.sleep(12)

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



async def retrieve(question: str, top_k: int = TOP_K) -> list[dict]:
    if collection.count() == 0:
        # Пустой индекс не мешает работе инструментов PostgreSQL
        return []

    vector = (await embed([question]))[0]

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

def _prepare_history(history: list[dict] | None) -> list[dict]:
    """Преобразует историю сообщений в формат Gemini."""

    if not history:
        return []

    prepared = []

    for message in history[-20:]:
        role = message.get("role")

        # Поддерживаем формат БД и формат frontend.
        content = message.get("content") or message.get("text")

        if role not in {"user", "assistant"}:
            continue

        if not isinstance(content, str) or not content.strip():
            continue

        content = content.strip()

        # Добавляем источники к предыдущим ответам ассистента.
        if role == "assistant":
            sources = message.get("sources") or []

            if sources:
                sources_text = []

                for source in sources:
                    title = source.get("title", "Без названия")
                    url = source.get("url")

                    if url:
                        sources_text.append(f"- {title}: {url}")
                    else:
                        sources_text.append(f"- {title}")

                if sources_text:
                    content += (
                        "\n\nИсточники предыдущего ответа:\n"
                        + "\n".join(sources_text)
                    )

        prepared.append({
            "role": role,
            "content": content
        })

    return prepared


def _time_off_operation_summary(name: str, result: dict) -> str | None:
    """Сохраняем результат операции независимо от последующего ответа LLM."""
    if name not in {"create_time_off_request", "cancel_time_off_request"}:
        return None
    request = result.get("data") if result.get("success") else result.get("request")
    if isinstance(request, dict):
        statuses = {
            "pending": "ожидает рассмотрения", "approved": "согласована",
            "rejected": "отклонена", "cancelled": "отменена",
        }
        prefix = "Заявка уже существует" if result.get("already_exists") else (
            "Заявка создана" if name == "create_time_off_request" else "Заявка отменена"
        )
        return f"{prefix}: {request['date']}. Статус: {statuses.get(request['status'], request['status'])}."
    # При сетевом сбое операция могла выполниться, даже если ответ не получен.
    return (
        "Не удалось подтвердить результат создания или отмены заявки. "
        "Проверь актуальный список заявок перед повторной попыткой."
    )


async def answer(
    question: str,
    history: list[dict] | None = None,
    *,
    user_id: int,
) -> dict:
    # Даже без найденных документов модель может использовать инструменты БД
    chunks = await retrieve(question)

    context_parts = []

    for i, chunk in enumerate(chunks, start=1):
        meta = chunk["metadata"]

        context_parts.append(
            f"[ID фрагмента: chunk_{i}]\n"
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

    system_prompt += f"\nТекущая дата в Москве (Europe/Moscow): {today_moscow().isoformat()}."

    # Передаём предыдущие сообщения и в выбор инструментов, и в итоговый ответ
    prepared_history = _prepare_history(history)
    messages = [
        {"role": "system", "content": system_prompt},
        *prepared_history,
        {"role": "user", "content": question},
    ]
    # Модель может повторно вызывать инструменты, например для отмены нескольких заявок
    available = {tool["function"]["name"]: tool for tool in TOOLS}
    
    # Статьи Habr, полученные в результате вызова инструмента.
    habr_articles = {}
    operation_results = []
    confirmation_questions = []
    preparation_errors = []
    
    # Ограничиваем число проходов, чтобы агент не зацикливался
    for _ in range(6):
        if not available:
            break
        try:
            selection = await client.chat.completions.create(
                model=CHAT_MODEL, messages=messages,
                tools=list(available.values()), tool_choice="auto", temperature=0.2,
            )
        except OpenAIError:
            if not (operation_results or confirmation_questions):
                raise
            logger.exception("AI request failed after time-off operations")
            return {
                "answer": "\n\n".join(operation_results + preparation_errors + confirmation_questions + [
                    "Не удалось завершить обработку всего сообщения. Проверь актуальный список заявок."
                ]),
                "sources": [],
            }
        message = selection.choices[0].message
        if not message.tool_calls:
            break
        # Сохраняем assistant tool_calls перед ответами role=tool
        messages.append(message.model_dump(exclude_none=True))
        for call in message.tool_calls:
            if call.function.name not in available:
                result = {"error": "Tool is unavailable"}
            else:
                result = await execute_tool(
                    call.function.name,
                    call.function.arguments,
                    user_id=user_id,
                )

                summary = _time_off_operation_summary(call.function.name, result)
                if summary:
                    operation_results.append(summary)

                # Выполняем весь набор вызовов, прежде чем показать вопросы по датам.
                if call.function.name == "prepare_time_off_request" and result.get("confirmation_question"):
                    confirmation_questions.append(result["confirmation_question"])
                elif call.function.name == "prepare_time_off_request":
                    if result.get("already_exists"):
                        preparation_errors.append(
                            f"На {result['request']['date']} уже есть активная заявка."
                        )
                    elif result.get("error"):
                        preparation_errors.append(result["error"])

                if call.function.name == "search_habr_articles" and isinstance(result, dict):
                    for article in result.get("articles", []):
                        article_id = article.get("id")

                        if isinstance(article_id, str):
                            habr_articles[article_id] = article

            messages.append({
                "role": "tool", "tool_call_id": call.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    # Запрашиваем структурированный ответ, чтобы отделить текст от выбора источников
    try:
        response = await client.beta.chat.completions.parse(
            model=CHAT_MODEL,
            messages=messages,
            temperature=0.2,
            response_format=GroundedAnswer,
        )
        parsed = response.choices[0].message.parsed

    except (
        ValidationError,
        LengthFinishReasonError,
        ContentFilterFinishReasonError
    ):
        logger.warning(
            "Model returned an invalid or incomplete structured answer"
        )
        parsed = None

    except OpenAIError:
        if not (operation_results or confirmation_questions):
            raise
        logger.exception("AI response failed after time-off operations")
        return {
            "answer": "\n\n".join(operation_results + preparation_errors + confirmation_questions),
            "sources": [],
        }

    if parsed is None or not parsed.answer.strip():
        if operation_results or preparation_errors or confirmation_questions:
            return {
                "answer": "\n\n".join(
                    operation_results + preparation_errors + confirmation_questions
                ),
                "sources": [],
            }
        return {
            "answer": (
                "Не получилось сформировать ответ. "
                "Попробуй задать вопрос ещё раз."
            ),
            "sources": []
        }

        # Разделяем ID фрагментов ChromaDB и статей Habr.
    known_chunk_ids = {
        f"chunk_{i}"
        for i in range(1, len(chunks) + 1)
    }

    known_habr_ids = set(habr_articles.keys())
    used_ids = set(parsed.used_chunk_ids)

    unknown_ids = used_ids - known_chunk_ids - known_habr_ids

    if unknown_ids:
        logger.warning("Ignored unknown source IDs in model answer")

    # Собираем использованные фрагменты ChromaDB.
    used_chunks = [
        chunk
        for i, chunk in enumerate(chunks, start=1)
        if f"chunk_{i}" in used_ids
    ]

    sources = _collect_sources(used_chunks)

    # Добавляем использованные статьи Habr.
    added_habr_ids = set()

    for article_id in parsed.used_chunk_ids:
        if article_id not in habr_articles:
            continue

        if article_id in added_habr_ids:
            continue

        article = habr_articles[article_id]

        sources.append({
            "title": article["title"],
            "url": article["url"],
            "source_type": "habr",
        })

        added_habr_ids.add(article_id)

    return {
        "answer": parsed.answer.strip(),
        "sources": sources,
    }
