from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError

from src.agent import rag


# ---------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------

def make_chunk(
    text="Текст фрагмента",
    source_id="source1",
    source_title="Документ",
    source_url="https://example.com",
    source_type="github",
):
    return {
        "text": text,
        "metadata": {
            "source_id": source_id,
            "source_title": source_title,
            "source_url": source_url,
            "source_type": source_type,
        },
        "distance": 0.5,
    }


def make_parsed(answer="Ответ модели", used_chunk_ids=None):
    return rag.GroundedAnswer(
        answer=answer,
        used_chunk_ids=used_chunk_ids or [],
    )


def make_parse_response(parsed):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(parsed=parsed)
            )
        ]
    )


def make_selection(message):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(message=message)
        ]
    )


# ---------------------------------------------------------------------
# GroundedAnswer
# ---------------------------------------------------------------------

def test_grounded_answer_valid():
    result = rag.GroundedAnswer(
        answer="Тестовый ответ",
        used_chunk_ids=["chunk_1", "article_1"],
    )

    assert result.answer == "Тестовый ответ"
    assert result.used_chunk_ids == ["chunk_1", "article_1"]


@pytest.mark.parametrize(
    "data",
    [
        {"answer": "", "used_chunk_ids": []},
        {"answer": "Ответ"},
        {"answer": "Ответ", "used_chunk_ids": ["chunk_1"], "extra": 1},
        {"answer": 123, "used_chunk_ids": []},
        {"answer": "Ответ", "used_chunk_ids": [123]},
    ],
)
def test_grounded_answer_invalid(data):
    with pytest.raises(ValidationError):
        rag.GroundedAnswer.model_validate(data)


# ---------------------------------------------------------------------
# embed
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_embed():
    response = SimpleNamespace(
        data=[
            SimpleNamespace(embedding=[0.1, 0.2]),
            SimpleNamespace(embedding=[0.3, 0.4]),
        ]
    )

    create = AsyncMock(return_value=response)
    client = SimpleNamespace(
        embeddings=SimpleNamespace(create=create)
    )

    monkeypatch_client = rag.client
    rag.client = client

    try:
        result = await rag.embed(["Первый текст", "Второй текст"])
    finally:
        rag.client = monkeypatch_client

    assert result == [[0.1, 0.2], [0.3, 0.4]]
    create.assert_awaited_once_with(
        model=rag.EMBEDDING_MODEL,
        input=["Первый текст", "Второй текст"],
    )


@pytest.mark.asyncio
async def test_embed_api_error(monkeypatch):
    create = AsyncMock(side_effect=RuntimeError("API error"))
    monkeypatch.setattr(
        rag.client.embeddings,
        "create",
        create,
    )

    with pytest.raises(RuntimeError, match="API error"):
        await rag.embed(["Текст"])


# ---------------------------------------------------------------------
# reindex
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_reindex_no_documents(monkeypatch):
    monkeypatch.setattr(rag, "load_documents", lambda _: [])

    with pytest.raises(RuntimeError, match="не найдено документов"):
        await rag.reindex()


@pytest.mark.asyncio
async def test_reindex_new_documents(monkeypatch, capsys):
    docs = [
        {
            "id": "doc1",
            "text": "Первый документ",
            "metadata": {"source": "test"},
        },
        {
            "id": "doc2",
            "text": "Второй документ",
            "metadata": {"source": "test"},
        },
    ]

    monkeypatch.setattr(rag, "load_documents", lambda _: docs)
    monkeypatch.setattr(
        rag.collection,
        "get",
        Mock(return_value={
            "ids": [],
            "documents": [],
            "metadatas": [],
        }),
    )

    embed_mock = AsyncMock(return_value=[[0.1], [0.2]])
    monkeypatch.setattr(rag, "embed", embed_mock)

    upsert_mock = Mock()
    monkeypatch.setattr(rag.collection, "upsert", upsert_mock)

    delete_mock = Mock()
    monkeypatch.setattr(rag.collection, "delete", delete_mock)

    result = await rag.reindex()

    assert result == 2
    embed_mock.assert_awaited_once_with([
        "Первый документ",
        "Второй документ",
    ])
    upsert_mock.assert_called_once_with(
        ids=["doc1", "doc2"],
        documents=["Первый документ", "Второй документ"],
        metadatas=[
            {"source": "test"},
            {"source": "test"},
        ],
        embeddings=[[0.1], [0.2]],
    )
    delete_mock.assert_not_called()

    output = capsys.readouterr().out
    assert "Всего chunks: 2" in output
    assert "Индексация завершена." in output


@pytest.mark.asyncio
async def test_reindex_skips_unchanged_documents(monkeypatch):
    docs = [
        {
            "id": "doc1",
            "text": "Актуальный текст",
            "metadata": {"source": "test"},
        }
    ]

    monkeypatch.setattr(rag, "load_documents", lambda _: docs)
    monkeypatch.setattr(
        rag.collection,
        "get",
        Mock(return_value={
            "ids": ["doc1"],
            "documents": ["Актуальный текст"],
            "metadatas": [{"source": "test"}],
        }),
    )

    embed_mock = AsyncMock()
    monkeypatch.setattr(rag, "embed", embed_mock)

    upsert_mock = Mock()
    monkeypatch.setattr(rag.collection, "upsert", upsert_mock)

    result = await rag.reindex()

    assert result == 1
    embed_mock.assert_not_awaited()
    upsert_mock.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "old_document",
    [
        {
            "text": "Старый текст",
            "metadata": {"source": "test"},
        },
        {
            "text": "Новый текст",
            "metadata": {"source": "old"},
        },
    ],
)
async def test_reindex_updates_changed_documents(
    monkeypatch,
    old_document,
):
    docs = [
        {
            "id": "doc1",
            "text": "Новый текст",
            "metadata": {"source": "test"},
        }
    ]

    monkeypatch.setattr(rag, "load_documents", lambda _: docs)
    monkeypatch.setattr(
        rag.collection,
        "get",
        Mock(return_value={
            "ids": ["doc1"],
            "documents": [old_document["text"]],
            "metadatas": [old_document["metadata"]],
        }),
    )

    embed_mock = AsyncMock(return_value=[[0.5]])
    monkeypatch.setattr(rag, "embed", embed_mock)

    upsert_mock = Mock()
    monkeypatch.setattr(rag.collection, "upsert", upsert_mock)

    await rag.reindex()

    embed_mock.assert_awaited_once_with(["Новый текст"])
    upsert_mock.assert_called_once()


@pytest.mark.asyncio
async def test_reindex_deletes_stale_documents(monkeypatch):
    docs = [
        {
            "id": "current",
            "text": "Актуальный документ",
            "metadata": {},
        }
    ]

    monkeypatch.setattr(rag, "load_documents", lambda _: docs)
    monkeypatch.setattr(
        rag.collection,
        "get",
        Mock(return_value={
            "ids": ["current", "stale1", "stale2"],
            "documents": [
                "Актуальный документ",
                "Старый документ 1",
                "Старый документ 2",
            ],
            "metadatas": [{}, {}, {}],
        }),
    )

    monkeypatch.setattr(
        rag,
        "embed",
        AsyncMock(return_value=[[0.1]]),
    )
    monkeypatch.setattr(rag.collection, "upsert", Mock())

    delete_mock = Mock()
    monkeypatch.setattr(rag.collection, "delete", delete_mock)

    await rag.reindex()

    delete_mock.assert_called_once_with(
        ids=["stale1", "stale2"]
    )


@pytest.mark.asyncio
async def test_reindex_does_not_delete_when_no_stale_documents(monkeypatch):
    docs = [
        {
            "id": "doc1",
            "text": "Текст",
            "metadata": {},
        }
    ]

    monkeypatch.setattr(rag, "load_documents", lambda _: docs)
    monkeypatch.setattr(
        rag.collection,
        "get",
        Mock(return_value={
            "ids": ["doc1"],
            "documents": ["Текст"],
            "metadatas": [{}],
        }),
    )

    delete_mock = Mock()
    monkeypatch.setattr(rag.collection, "delete", delete_mock)

    await rag.reindex()

    delete_mock.assert_not_called()


@pytest.mark.asyncio
async def test_reindex_splits_into_batches(monkeypatch):
    docs = [
        {
            "id": f"doc{i}",
            "text": f"Текст {i}",
            "metadata": {},
        }
        for i in range(21)
    ]

    monkeypatch.setattr(rag, "load_documents", lambda _: docs)
    monkeypatch.setattr(
        rag.collection,
        "get",
        Mock(return_value={
            "ids": [],
            "documents": [],
            "metadatas": [],
        }),
    )

    embed_mock = AsyncMock(
        side_effect=[
            [[0.1]] * 20,
            [[0.2]],
        ]
    )
    monkeypatch.setattr(rag, "embed", embed_mock)

    upsert_mock = Mock()
    monkeypatch.setattr(rag.collection, "upsert", upsert_mock)

    sleep_mock = AsyncMock()
    monkeypatch.setattr(rag.asyncio, "sleep", sleep_mock)

    result = await rag.reindex()

    assert result == 21
    assert embed_mock.await_count == 2
    assert upsert_mock.call_count == 2
    sleep_mock.assert_awaited_once_with(12)


@pytest.mark.asyncio
async def test_reindex_embed_error_stops_indexing(monkeypatch):
    docs = [
        {
            "id": "doc1",
            "text": "Текст",
            "metadata": {},
        }
    ]

    monkeypatch.setattr(rag, "load_documents", lambda _: docs)
    monkeypatch.setattr(
        rag.collection,
        "get",
        Mock(return_value={
            "ids": [],
            "documents": [],
            "metadatas": [],
        }),
    )
    monkeypatch.setattr(
        rag,
        "embed",
        AsyncMock(side_effect=RuntimeError("Embedding error")),
    )

    upsert_mock = Mock()
    monkeypatch.setattr(rag.collection, "upsert", upsert_mock)

    with pytest.raises(RuntimeError, match="Embedding error"):
        await rag.reindex()

    upsert_mock.assert_not_called()


# ---------------------------------------------------------------------
# retrieve
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_retrieve_empty_collection(monkeypatch):
    monkeypatch.setattr(
        rag.collection,
        "count",
        Mock(return_value=0),
    )

    embed_mock = AsyncMock()
    monkeypatch.setattr(rag, "embed", embed_mock)

    result = await rag.retrieve("Вопрос")

    assert result == []
    embed_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_retrieve_returns_relevant_documents(monkeypatch):
    monkeypatch.setattr(
        rag.collection,
        "count",
        Mock(return_value=2),
    )
    monkeypatch.setattr(
        rag,
        "embed",
        AsyncMock(return_value=[[0.1, 0.2]]),
    )

    query_mock = Mock(return_value={
        "documents": [["Документ 1", "Документ 2"]],
        "metadatas": [[{"id": 1}, {"id": 2}]],
        "distances": [[0.5, 0.8]],
    })
    monkeypatch.setattr(rag.collection, "query", query_mock)
    monkeypatch.setattr(rag, "MIN_RELEVANCE_DISTANCE", 0.7)

    result = await rag.retrieve("Вопрос", top_k=5)

    assert result == [
        {
            "text": "Документ 1",
            "metadata": {"id": 1},
            "distance": 0.5,
        }
    ]

    query_mock.assert_called_once_with(
        query_embeddings=[[0.1, 0.2]],
        n_results=5,
        include=["documents", "metadatas", "distances"],
    )


@pytest.mark.asyncio
async def test_retrieve_includes_document_at_distance_threshold(monkeypatch):
    monkeypatch.setattr(
        rag.collection,
        "count",
        Mock(return_value=1),
    )
    monkeypatch.setattr(
        rag,
        "embed",
        AsyncMock(return_value=[[0.1]]),
    )
    monkeypatch.setattr(
        rag.collection,
        "query",
        Mock(return_value={
            "documents": [["Документ"]],
            "metadatas": [[{}]],
            "distances": [[1.25]],
        }),
    )
    monkeypatch.setattr(rag, "MIN_RELEVANCE_DISTANCE", 1.25)

    result = await rag.retrieve("Вопрос")

    assert len(result) == 1


@pytest.mark.asyncio
async def test_retrieve_returns_empty_when_all_documents_irrelevant(monkeypatch):
    monkeypatch.setattr(
        rag.collection,
        "count",
        Mock(return_value=1),
    )
    monkeypatch.setattr(
        rag,
        "embed",
        AsyncMock(return_value=[[0.1]]),
    )
    monkeypatch.setattr(
        rag.collection,
        "query",
        Mock(return_value={
            "documents": [["Документ"]],
            "metadatas": [[{}]],
            "distances": [[2.0]],
        }),
    )
    monkeypatch.setattr(rag, "MIN_RELEVANCE_DISTANCE", 1.25)

    result = await rag.retrieve("Вопрос")

    assert result == []


@pytest.mark.asyncio
async def test_retrieve_embed_error(monkeypatch):
    monkeypatch.setattr(
        rag.collection,
        "count",
        Mock(return_value=1),
    )
    monkeypatch.setattr(
        rag,
        "embed",
        AsyncMock(side_effect=RuntimeError("Embedding error")),
    )

    with pytest.raises(RuntimeError, match="Embedding error"):
        await rag.retrieve("Вопрос")


# ---------------------------------------------------------------------
# _collect_sources
# ---------------------------------------------------------------------

def test_collect_sources():
    chunks = [
        make_chunk(source_id="source1", source_title="Документ 1"),
        make_chunk(source_id="source1", source_title="Документ 1"),
        make_chunk(
            source_id="source2",
            source_title="Документ 2",
            source_url="https://example.org",
        ),
    ]

    result = rag._collect_sources(chunks)

    assert result == [
        {
            "title": "Документ 1",
            "url": "https://example.com",
            "source_type": "github",
        },
        {
            "title": "Документ 2",
            "url": "https://example.org",
            "source_type": "github",
        },
    ]


def test_collect_sources_skips_missing_source_id():
    chunks = [
        {
            "text": "Текст",
            "metadata": {
                "source_title": "Документ",
            },
        }
    ]

    assert rag._collect_sources(chunks) == []


def test_collect_sources_skips_missing_title():
    chunks = [
        {
            "text": "Текст",
            "metadata": {
                "source_id": "source1",
                "source_url": "https://example.com",
            },
        }
    ]

    assert rag._collect_sources(chunks) == []


def test_collect_sources_uses_default_source_type():
    chunks = [
        {
            "text": "Текст",
            "metadata": {
                "source_id": "source1",
                "source_title": "Документ",
            },
        }
    ]

    result = rag._collect_sources(chunks)

    assert result == [
        {
            "title": "Документ",
            "url": "",
            "source_type": "unknown",
        }
    ]


# ---------------------------------------------------------------------
# _prepare_history
# ---------------------------------------------------------------------

@pytest.mark.parametrize("history", [None, [], ()])
def test_prepare_history_empty(history):
    assert rag._prepare_history(history) == []


def test_prepare_history_supports_content_and_text():
    history = [
        {"role": "user", "content": "Вопрос"},
        {"role": "assistant", "text": "Ответ"},
    ]

    result = rag._prepare_history(history)

    assert result == [
        {"role": "user", "content": "Вопрос"},
        {"role": "assistant", "content": "Ответ"},
    ]


def test_prepare_history_ignores_invalid_messages():
    history = [
        {"role": "system", "content": "Системное сообщение"},
        {"role": "user", "content": ""},
        {"role": "assistant", "content": "   "},
        {"role": "user", "content": 123},
        {"role": "user", "content": "Нужное сообщение"},
    ]

    result = rag._prepare_history(history)

    assert result == [
        {"role": "user", "content": "Нужное сообщение"}
    ]


def test_prepare_history_strips_content():
    history = [
        {"role": "user", "content": "  Вопрос  "}
    ]

    result = rag._prepare_history(history)

    assert result == [
        {"role": "user", "content": "Вопрос"}
    ]


def test_prepare_history_adds_sources_with_urls():
    history = [
        {
            "role": "assistant",
            "content": "Предыдущий ответ",
            "sources": [
                {
                    "title": "Документ 1",
                    "url": "https://example.com",
                },
                {
                    "title": "Документ 2",
                },
            ],
        }
    ]

    result = rag._prepare_history(history)

    assert result[0]["content"] == (
        "Предыдущий ответ\n\n"
        "Источники предыдущего ответа:\n"
        "- Документ 1: https://example.com\n"
        "- Документ 2"
    )


def test_prepare_history_does_not_add_sources_to_user_message():
    history = [
        {
            "role": "user",
            "content": "Вопрос",
            "sources": [{"title": "Документ"}],
        }
    ]

    result = rag._prepare_history(history)

    assert result == [
        {"role": "user", "content": "Вопрос"}
    ]


def test_prepare_history_uses_only_last_twenty_messages():
    history = [
        {"role": "user", "content": f"Сообщение {i}"}
        for i in range(25)
    ]

    result = rag._prepare_history(history)

    assert len(result) == 20
    assert result[0]["content"] == "Сообщение 5"
    assert result[-1]["content"] == "Сообщение 24"


# ---------------------------------------------------------------------
# answer
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_answer_returns_answer_without_sources(monkeypatch):
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Системный промпт: {context}"),
    )

    create_mock = AsyncMock(
        return_value=make_selection(
            SimpleNamespace(tool_calls=None)
        )
    )
    parse_mock = AsyncMock(
        return_value=make_parse_response(
            make_parsed("Готовый ответ")
        )
    )

    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        create_mock,
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        parse_mock,
    )

    result = await rag.answer("Вопрос", user_id=1)

    assert result == {
        "answer": "Готовый ответ",
        "sources": [],
    }

    create_mock.assert_awaited_once()
    parse_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_answer_includes_retrieved_context(monkeypatch):
    chunks = [make_chunk(text="Полезная информация")]

    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=chunks),
    )

    read_text_mock = Mock(return_value="Промпт: {context}")
    monkeypatch.setattr(rag.Path, "read_text", read_text_mock)

    create_mock = AsyncMock(
        return_value=make_selection(
            SimpleNamespace(tool_calls=None)
        )
    )
    parse_mock = AsyncMock(
        return_value=make_parse_response(make_parsed())
    )

    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        create_mock,
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        parse_mock,
    )

    await rag.answer("Вопрос", user_id=1)

    messages = create_mock.await_args.kwargs["messages"]

    assert "Полезная информация" in messages[0]["content"]
    assert "chunk_1" in messages[0]["content"]
    assert "Документ" in messages[0]["content"]


@pytest.mark.asyncio
async def test_answer_passes_prepared_history(monkeypatch):
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )

    history = [
        {"role": "user", "content": "Старый вопрос"},
        {"role": "assistant", "content": "Старый ответ"},
    ]

    create_mock = AsyncMock(
        return_value=make_selection(
            SimpleNamespace(tool_calls=None)
        )
    )
    parse_mock = AsyncMock(
        return_value=make_parse_response(make_parsed())
    )

    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        create_mock,
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        parse_mock,
    )

    await rag.answer(
        "Новый вопрос",
        history=history,
        user_id=1,
    )

    messages = create_mock.await_args.kwargs["messages"]

    assert messages[1] == {
        "role": "user",
        "content": "Старый вопрос",
    }
    assert messages[2] == {
        "role": "assistant",
        "content": "Старый ответ",
    }
    assert messages[3] == {
        "role": "user",
        "content": "Новый вопрос",
    }


@pytest.mark.asyncio
async def test_answer_returns_fallback_when_parsed_is_none(monkeypatch):
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )

    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        AsyncMock(
            return_value=make_selection(
                SimpleNamespace(tool_calls=None)
            )
        ),
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(
            return_value=make_parse_response(None)
        ),
    )

    result = await rag.answer("Вопрос", user_id=1)

    assert result == {
        "answer": (
            "Не получилось сформировать ответ. "
            "Попробуй задать вопрос ещё раз."
        ),
        "sources": [],
    }


@pytest.mark.asyncio
async def test_answer_returns_fallback_when_answer_is_blank(monkeypatch):
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        AsyncMock(
            return_value=make_selection(
                SimpleNamespace(tool_calls=None)
            )
        ),
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(
            return_value=make_parse_response(
                make_parsed("   ")
            )
        ),
    )

    result = await rag.answer("Вопрос", user_id=1)

    assert result["sources"] == []
    assert "Не получилось сформировать ответ" in result["answer"]


@pytest.mark.asyncio
async def test_answer_returns_fallback_on_validation_error(monkeypatch):
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        AsyncMock(
            return_value=make_selection(
                SimpleNamespace(tool_calls=None)
            )
        ),
    )

    try:
        rag.GroundedAnswer.model_validate({
            "answer": "",
            "used_chunk_ids": [],
        })
    except ValidationError as error:
        validation_error = error

    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(side_effect=validation_error),
    )

    result = await rag.answer("Вопрос", user_id=1)

    assert result["sources"] == []
    assert "Не получилось сформировать ответ" in result["answer"]


@pytest.mark.asyncio
async def test_answer_returns_only_used_sources(monkeypatch):
    chunks = [
        make_chunk(
            text="Первый фрагмент",
            source_id="source1",
            source_title="Первый документ",
        ),
        make_chunk(
            text="Второй фрагмент",
            source_id="source2",
            source_title="Второй документ",
        ),
    ]

    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=chunks),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        AsyncMock(
            return_value=make_selection(
                SimpleNamespace(tool_calls=None)
            )
        ),
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(
            return_value=make_parse_response(
                make_parsed(
                    "Ответ",
                    ["chunk_2"],
                )
            )
        ),
    )

    result = await rag.answer("Вопрос", user_id=1)

    assert result["sources"] == [
        {
            "title": "Второй документ",
            "url": "https://example.com",
            "source_type": "github",
        }
    ]


@pytest.mark.asyncio
async def test_answer_ignores_unknown_source_ids(monkeypatch, caplog):
    chunks = [make_chunk()]

    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=chunks),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        AsyncMock(
            return_value=make_selection(
                SimpleNamespace(tool_calls=None)
            )
        ),
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(
            return_value=make_parse_response(
                make_parsed("Ответ", ["unknown_id"])
            )
        ),
    )

    result = await rag.answer("Вопрос", user_id=1)

    assert result["sources"] == []
    assert "Ignored unknown source IDs" in caplog.text


@pytest.mark.asyncio
async def test_answer_strips_final_answer(monkeypatch):
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        AsyncMock(
            return_value=make_selection(
                SimpleNamespace(tool_calls=None)
            )
        ),
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(
            return_value=make_parse_response(
                make_parsed("  Ответ с пробелами  ")
            )
        ),
    )

    result = await rag.answer("Вопрос", user_id=1)

    assert result["answer"] == "Ответ с пробелами"


# ---------------------------------------------------------------------
# Вызов инструментов внутри answer
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_answer_executes_tool_and_adds_result_to_messages(monkeypatch):
    tool_call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(
            name="test_tool",
            arguments='{"query": "test"}',
        ),
    )

    tool_message = SimpleNamespace(
        tool_calls=[tool_call],
        model_dump=Mock(return_value={
            "role": "assistant",
            "tool_calls": [],
        }),
    )

    no_tools_message = SimpleNamespace(tool_calls=None)

    create_mock = AsyncMock(
        side_effect=[
            make_selection(tool_message),
            make_selection(no_tools_message),
        ]
    )

    parse_mock = AsyncMock(
        return_value=make_parse_response(make_parsed())
    )

    execute_mock = AsyncMock(
        return_value={"result": "Найдено"}
    )

    monkeypatch.setattr(rag, "TOOLS", [
        {
            "function": {
                "name": "test_tool",
            }
        }
    ])
    monkeypatch.setattr(rag, "execute_tool", execute_mock)
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        create_mock,
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        parse_mock,
    )

    result = await rag.answer("Вопрос", user_id=42)

    assert result["answer"] == "Ответ модели"

    execute_mock.assert_awaited_once_with(
        "test_tool",
        '{"query": "test"}',
        user_id=42,
    )

    messages = parse_mock.await_args.kwargs["messages"]

    assert any(
        message.get("role") == "tool"
        and message.get("tool_call_id") == "call_1"
        and "Найдено" in message.get("content", "")
        for message in messages
    )


@pytest.mark.asyncio
async def test_answer_executes_each_tool_only_once(monkeypatch):
    tool_call_1 = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(
            name="tool1",
            arguments="{}",
        ),
    )
    tool_call_2 = SimpleNamespace(
        id="call_2",
        function=SimpleNamespace(
            name="tool2",
            arguments="{}",
        ),
    )

    first_message = SimpleNamespace(
        tool_calls=[tool_call_1, tool_call_2],
        model_dump=Mock(return_value={
            "role": "assistant",
            "tool_calls": [],
        }),
    )

    create_mock = AsyncMock(
        side_effect=[
            make_selection(first_message),
            make_selection(
                SimpleNamespace(tool_calls=None)
            ),
        ]
    )

    execute_mock = AsyncMock(return_value={"ok": True})

    monkeypatch.setattr(rag, "TOOLS", [
        {"function": {"name": "tool1"}},
        {"function": {"name": "tool2"}},
    ])
    monkeypatch.setattr(rag, "execute_tool", execute_mock)
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        create_mock,
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(
            return_value=make_parse_response(make_parsed())
        ),
    )

    await rag.answer("Вопрос", user_id=1)

    assert execute_mock.await_count == 2


@pytest.mark.asyncio
async def test_answer_adds_habr_sources(monkeypatch):
    article = {
        "id": "habr_1",
        "title": "Статья Habr",
        "url": "https://habr.com/article",
    }

    tool_call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(
            name="search_habr_articles",
            arguments="{}",
        ),
    )

    tool_message = SimpleNamespace(
        tool_calls=[tool_call],
        model_dump=Mock(return_value={
            "role": "assistant",
            "tool_calls": [],
        }),
    )

    create_mock = AsyncMock(
        side_effect=[
            make_selection(tool_message),
            make_selection(
                SimpleNamespace(tool_calls=None)
            ),
        ]
    )

    execute_mock = AsyncMock(
        return_value={"articles": [article]}
    )

    monkeypatch.setattr(rag, "TOOLS", [
        {"function": {"name": "search_habr_articles"}}
    ])
    monkeypatch.setattr(rag, "execute_tool", execute_mock)
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        create_mock,
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(
            return_value=make_parse_response(
                make_parsed("Ответ", ["habr_1"])
            )
        ),
    )

    result = await rag.answer("Вопрос", user_id=1)

    assert result["sources"] == [
        {
            "title": "Статья Habr",
            "url": "https://habr.com/article",
            "source_type": "habr",
        }
    ]


@pytest.mark.asyncio
async def test_answer_ignores_duplicate_habr_ids(monkeypatch):
    article = {
        "id": "habr_1",
        "title": "Статья Habr",
        "url": "https://habr.com/article",
    }

    tool_call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(
            name="search_habr_articles",
            arguments="{}",
        ),
    )

    tool_message = SimpleNamespace(
        tool_calls=[tool_call],
        model_dump=Mock(return_value={
            "role": "assistant",
            "tool_calls": [],
        }),
    )

    monkeypatch.setattr(rag, "TOOLS", [
        {"function": {"name": "search_habr_articles"}}
    ])
    monkeypatch.setattr(
        rag,
        "execute_tool",
        AsyncMock(return_value={"articles": [article]}),
    )
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        AsyncMock(
            side_effect=[
                make_selection(tool_message),
                make_selection(
                    SimpleNamespace(tool_calls=None)
                ),
            ]
        ),
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(
            return_value=make_parse_response(
                make_parsed(
                    "Ответ",
                    ["habr_1", "habr_1"],
                )
            )
        ),
    )

    result = await rag.answer("Вопрос", user_id=1)

    assert len(result["sources"]) == 1


@pytest.mark.asyncio
async def test_answer_handles_unavailable_tool(monkeypatch):
    tool_call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(
            name="unknown_tool",
            arguments="{}",
        ),
    )

    tool_message = SimpleNamespace(
        tool_calls=[tool_call],
        model_dump=Mock(return_value={
            "role": "assistant",
            "tool_calls": [],
        }),
    )

    parse_mock = AsyncMock(
        return_value=make_parse_response(make_parsed())
    )

    execute_mock = AsyncMock()

    monkeypatch.setattr(
        rag,
        "TOOLS",
        [
            {
                "type": "function",
                "function": {
                    "name": "available_tool",
                    "description": "Test tool",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                    },
                },
            }
        ],
    )    
    
    monkeypatch.setattr(rag, "execute_tool", execute_mock)
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        AsyncMock(
            return_value=make_selection(tool_message)
        ),
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        parse_mock,
    )

    await rag.answer("Вопрос", user_id=1)

    execute_mock.assert_not_awaited()

    messages = parse_mock.await_args.kwargs["messages"]

    assert any(
        message.get("role") == "tool"
        and "unavailable" in message.get("content", "")
        for message in messages
    )
    
# ---------------------------------------------------------------------
# _time_off_operation_summary
# ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "result", "expected"),
    [
        (
            "create_time_off_request",
            {
                "success": True,
                "data": {
                    "date": "2026-11-20",
                    "status": "pending",
                },
            },
            "Заявка создана: 2026-11-20. Статус: ожидает рассмотрения.",
        ),
        (
            "cancel_time_off_request",
            {
                "success": True,
                "data": {
                    "date": "2026-11-20",
                    "status": "cancelled",
                },
            },
            "Заявка отменена: 2026-11-20. Статус: отменена.",
        ),
        (
            "create_time_off_request",
            {
                "success": False,
                "already_exists": True,
                "request": {
                    "date": "2026-11-20",
                    "status": "approved",
                },
            },
            "Заявка уже существует: 2026-11-20. Статус: согласована.",
        ),
        (
            "create_time_off_request",
            {
                "success": True,
                "data": {
                    "date": "2026-11-20",
                    "status": "custom",
                },
            },
            "Заявка создана: 2026-11-20. Статус: custom.",
        ),
    ],
)
def test_time_off_operation_summary(name, result, expected):
    assert rag._time_off_operation_summary(name, result) == expected


@pytest.mark.parametrize(
    "name",
    [
        "search_habr_articles",
        "get_my_checklists",
        "get_my_profile",
    ],
)
def test_time_off_operation_summary_returns_none_for_other_tools(name):
    assert rag._time_off_operation_summary(name, {}) is None


@pytest.mark.parametrize(
    ("name", "result"),
    [
        ("create_time_off_request", {"success": True}),
        ("cancel_time_off_request", {"success": False}),
    ],
)
def test_time_off_operation_summary_handles_missing_request(name, result):
    assert rag._time_off_operation_summary(name, result) == (
        "Не удалось подтвердить результат создания или отмены заявки. "
        "Проверь актуальный список заявок перед повторной попыткой."
    )


# ---------------------------------------------------------------------
# answer: операции с отгулами
# ---------------------------------------------------------------------


def setup_answer_tool(
    monkeypatch,
    tool_name,
    tool_result,
    parsed=None,
    *,
    create_side_effect=None,
    parse_side_effect=None,
):
    """Настраивает answer для вызова одного инструмента."""

    tool_call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(
            name=tool_name,
            arguments="{}",
        ),
    )

    tool_message = SimpleNamespace(
        tool_calls=[tool_call],
        model_dump=Mock(return_value={
            "role": "assistant",
            "tool_calls": [],
        }),
    )

    no_tools_message = SimpleNamespace(tool_calls=None)

    if create_side_effect is None:
        create_side_effect = [
            make_selection(tool_message),
            make_selection(no_tools_message),
        ]

    create_mock = AsyncMock(side_effect=create_side_effect)

    if parse_side_effect is not None:
        parse_mock = AsyncMock(side_effect=parse_side_effect)
    else:
        parse_mock = AsyncMock(
            return_value=make_parse_response(
                parsed or make_parsed()
            )
        )

    execute_mock = AsyncMock(return_value=tool_result)

    monkeypatch.setattr(
        rag,
        "TOOLS",
        [{"function": {"name": tool_name}}],
    )
    monkeypatch.setattr(rag, "execute_tool", execute_mock)
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        create_mock,
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        parse_mock,
    )

    return execute_mock, create_mock, parse_mock


@pytest.mark.asyncio
async def test_answer_preserves_create_operation_result(monkeypatch):
    request = {
        "date": "2026-11-20",
        "status": "pending",
    }

    execute_mock, _, _ = setup_answer_tool(
        monkeypatch,
        "create_time_off_request",
        {
            "success": True,
            "data": request,
        },
        parsed=None,
        parse_side_effect=[
            make_parse_response(None),
        ],
    )

    result = await rag.answer("Создай заявку", user_id=1)

    assert result == {
        "answer": (
            "Заявка создана: 2026-11-20. "
            "Статус: ожидает рассмотрения."
        ),
        "sources": [],
    }

    execute_mock.assert_awaited_once_with(
        "create_time_off_request",
        "{}",
        user_id=1,
    )


@pytest.mark.asyncio
async def test_answer_preserves_cancel_operation_result(monkeypatch):
    execute_mock, _, _ = setup_answer_tool(
        monkeypatch,
        "cancel_time_off_request",
        {
            "success": True,
            "data": {
                "date": "2026-11-20",
                "status": "cancelled",
            },
        },
        parse_side_effect=[
            make_parse_response(None),
        ],
    )

    result = await rag.answer("Отмени заявку", user_id=1)

    assert result == {
        "answer": (
            "Заявка отменена: 2026-11-20. "
            "Статус: отменена."
        ),
        "sources": [],
    }

    execute_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_answer_returns_confirmation_question_when_parsed_is_none(
    monkeypatch,
):
    question = "Подтверди создание заявки на 20.11.2026."

    setup_answer_tool(
        monkeypatch,
        "prepare_time_off_request",
        {
            "confirmation_question": question,
        },
        parse_side_effect=[
            make_parse_response(None),
        ],
    )

    result = await rag.answer("Хочу отгул", user_id=1)

    assert result == {
        "answer": question,
        "sources": [],
    }


@pytest.mark.asyncio
async def test_answer_returns_preparation_error_when_parsed_is_none(
    monkeypatch,
):
    error = "Дата отгула должна быть не раньше завтрашнего дня."

    setup_answer_tool(
        monkeypatch,
        "prepare_time_off_request",
        {
            "error": error,
        },
        parse_side_effect=[
            make_parse_response(None),
        ],
    )

    result = await rag.answer("Хочу отгул", user_id=1)

    assert result == {
        "answer": error,
        "sources": [],
    }


@pytest.mark.asyncio
async def test_answer_returns_duplicate_request_error_when_parsed_is_none(
    monkeypatch,
):
    setup_answer_tool(
        monkeypatch,
        "prepare_time_off_request",
        {
            "already_exists": True,
            "request": {
                "date": "2026-11-20",
                "status": "pending",
            },
        },
        parse_side_effect=[
            make_parse_response(None),
        ],
    )

    result = await rag.answer("Хочу отгул", user_id=1)

    assert result == {
        "answer": "На 2026-11-20 уже есть активная заявка.",
        "sources": [],
    }


@pytest.mark.asyncio
async def test_answer_returns_operation_result_when_final_llm_call_fails(
    monkeypatch,
):
    setup_answer_tool(
        monkeypatch,
        "create_time_off_request",
        {
            "success": True,
            "data": {
                "date": "2026-11-20",
                "status": "pending",
            },
        },
        parse_side_effect=[
            rag.OpenAIError("LLM error"),
        ],
    )

    result = await rag.answer("Создай заявку", user_id=1)

    assert result == {
        "answer": (
            "Заявка создана: 2026-11-20. "
            "Статус: ожидает рассмотрения."
        ),
        "sources": [],
    }


@pytest.mark.asyncio
async def test_answer_returns_operation_result_when_tool_selection_fails(
    monkeypatch,
):
    tool_call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(
            name="create_time_off_request",
            arguments="{}",
        ),
    )

    tool_message = SimpleNamespace(
        tool_calls=[tool_call],
        model_dump=Mock(return_value={
            "role": "assistant",
            "tool_calls": [],
        }),
    )

    create_mock = AsyncMock(
        side_effect=[
            make_selection(tool_message),
            rag.OpenAIError("LLM error"),
        ],
    )

    monkeypatch.setattr(
        rag,
        "TOOLS",
        [{"function": {"name": "create_time_off_request"}}],
    )
    monkeypatch.setattr(
        rag,
        "execute_tool",
        AsyncMock(
            return_value={
                "success": True,
                "data": {
                    "date": "2026-11-20",
                    "status": "pending",
                },
            }
        ),
    )
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        create_mock,
    )

    result = await rag.answer("Создай заявку", user_id=1)

    assert result == {
        "answer": (
            "Заявка создана: 2026-11-20. "
            "Статус: ожидает рассмотрения."
            "\n\n"
            "Не удалось завершить обработку всего сообщения. "
            "Проверь актуальный список заявок."
        ),
        "sources": [],
    }


@pytest.mark.asyncio
async def test_answer_reraises_llm_error_when_no_operation_was_performed(
    monkeypatch,
):
    monkeypatch.setattr(
        rag,
        "TOOLS",
        [{"function": {"name": "test_tool"}}],
    )
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        AsyncMock(
            side_effect=rag.OpenAIError("LLM error"),
        ),
    )

    with pytest.raises(rag.OpenAIError, match="LLM error"):
        await rag.answer("Вопрос", user_id=1)


# ---------------------------------------------------------------------
# answer: ограничение количества вызовов инструментов
# ---------------------------------------------------------------------


@pytest.mark.asyncio
async def test_answer_limits_tool_calls_to_six_iterations(monkeypatch):
    tool_calls = [
        SimpleNamespace(
            id=f"call_{i}",
            function=SimpleNamespace(
                name="test_tool",
                arguments="{}",
            ),
        )
        for i in range(6)
    ]

    selections = []

    for tool_call in tool_calls:
        message = SimpleNamespace(
            tool_calls=[tool_call],
            model_dump=Mock(return_value={
                "role": "assistant",
                "tool_calls": [],
            }),
        )
        selections.append(make_selection(message))

    create_mock = AsyncMock(side_effect=selections)
    execute_mock = AsyncMock(return_value={"ok": True})

    monkeypatch.setattr(
        rag,
        "TOOLS",
        [{"function": {"name": "test_tool"}}],
    )
    monkeypatch.setattr(rag, "execute_tool", execute_mock)
    monkeypatch.setattr(
        rag,
        "retrieve",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        rag.Path,
        "read_text",
        Mock(return_value="Промпт"),
    )
    monkeypatch.setattr(
        rag.client.chat.completions,
        "create",
        create_mock,
    )
    monkeypatch.setattr(
        rag.client.beta.chat.completions,
        "parse",
        AsyncMock(
            return_value=make_parse_response(
                make_parsed("Ответ после инструментов")
            )
        ),
    )

    result = await rag.answer("Выполни действия", user_id=1)

    assert result["answer"] == "Ответ после инструментов"
    assert create_mock.await_count == 6
    assert execute_mock.await_count == 6