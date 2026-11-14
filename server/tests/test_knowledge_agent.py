
import json

import pytest

from src.agent.knowledge import (
    _read_json,
    _clean_metadata,
    _text_chunks,
    _load_source_catalog,
    _get_source_info,
    load_documents,
)


def write_json(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False),
        encoding="utf-8",
    )


# _read_json


def test_read_json_file_not_found(tmp_path):
    result = _read_json(tmp_path / "missing.json")

    assert result == []


def test_read_json_success(tmp_path):
    path = tmp_path / "data.json"
    data = [{"id": 1}, {"id": 2}]

    write_json(path, data)

    assert _read_json(path) == data


def test_read_json_not_list(tmp_path):
    path = tmp_path / "data.json"

    write_json(path, {"id": 1})

    assert _read_json(path) == []


def test_read_json_invalid_json(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text("{invalid json}", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        _read_json(path)


# _clean_metadata


def test_clean_metadata_scalar_values():
    metadata = {
        "string": "hello",
        "integer": 10,
        "float": 1.5,
        "boolean": True,
        "none": None,
    }

    result = _clean_metadata(metadata)

    assert result == {
        "string": "hello",
        "integer": 10,
        "float": 1.5,
        "boolean": True,
    }


def test_clean_metadata_complex_values():
    metadata = {
        "list": ["python", "testing"],
        "dict": {"key": "value"},
        "tuple": (1, 2),
    }

    result = _clean_metadata(metadata)

    assert result == {
        "list": '["python", "testing"]',
        "dict": '{"key": "value"}',
        "tuple": "[1, 2]",
    }


def test_clean_metadata_empty():
    assert _clean_metadata({}) == {}


# _text_chunks


def test_text_chunks_empty_text():
    assert _text_chunks("") == []


def test_text_chunks_whitespace():
    assert _text_chunks("   \n\t  ") == []


def test_text_chunks_normalization():
    result = _text_chunks("Hello   world.\n\nHow   are you?")

    assert result == [
        "Hello world. How are you?"
    ]


def test_text_chunks_split_by_max_chars():
    text = "First sentence. Second sentence. Third sentence."

    result = _text_chunks(text, max_chars=25)

    assert result == [
        "First sentence.",
        "Second sentence.",
        "Third sentence.",
    ]


def test_text_chunks_single_long_sentence():
    text = "A" * 50

    result = _text_chunks(text, max_chars=10)

    assert result == [text]


def test_text_chunks_default_max_chars():
    text = ("A" * 600) + ". " + ("B" * 600) + "."

    result = _text_chunks(text)

    assert len(result) == 2


# _load_source_catalog


def test_load_source_catalog(tmp_path):
    data = [
        {"source_id": "doc1", "title": "Document 1"},
        {"source_id": "doc2", "title": "Document 2"},
    ]

    write_json(tmp_path / "source_catalog.json", data)

    result = _load_source_catalog(tmp_path)

    assert result == {
        "doc1": data[0],
        "doc2": data[1],
    }


def test_load_source_catalog_without_source_id(tmp_path):
    write_json(
        tmp_path / "source_catalog.json",
        [
            {"title": "Without ID"},
            {"source_id": "doc1", "title": "Document 1"},
        ],
    )

    result = _load_source_catalog(tmp_path)

    assert result == {
        "doc1": {
            "source_id": "doc1",
            "title": "Document 1",
        }
    }


def test_load_source_catalog_file_missing(tmp_path):
    assert _load_source_catalog(tmp_path) == {}


# _get_source_info


def test_get_source_info_from_metadata():
    meta = {
        "document_id": "doc1",
        "source_id": "source1",
        "source_title": "Test title",
        "source_url": "https://example.com",
    }

    result = _get_source_info(meta, {})

    assert result == {
        "source_id": "source1",
        "source_title": "Test title",
        "source_url": "https://example.com",
    }


def test_get_source_info_from_catalog():
    meta = {
        "document_id": "doc1",
    }

    catalog = {
        "doc1": {
            "title": "Catalog title",
            "url": "https://example.com",
        }
    }

    result = _get_source_info(meta, catalog)

    assert result == {
        "source_id": "doc1",
        "source_title": "Catalog title",
        "source_url": "https://example.com",
    }


def test_get_source_info_metadata_priority():
    meta = {
        "document_id": "doc1",
        "source_id": "source1",
        "source_title": "Metadata title",
        "source_url": "https://metadata.com",
    }

    catalog = {
        "doc1": {
            "title": "Catalog title",
            "url": "https://catalog.com",
        }
    }

    result = _get_source_info(meta, catalog)

    assert result["source_id"] == "source1"
    assert result["source_title"] == "Catalog title"
    assert result["source_url"] == "https://metadata.com"


@pytest.mark.parametrize(
    "field",
    [
        "document_id",
        "source_file",
        "source_name",
        "article_title",
        "source_title",
        "source_url",
    ],
)
def test_get_source_info_source_id_fallbacks(field):
    meta = {field: "test-id"}

    result = _get_source_info(meta, {})

    assert result["source_id"] == "test-id"


def test_get_source_info_default_values():
    result = _get_source_info({}, {})

    assert result == {
        "source_id": "",
        "source_title": "Материал Avito",
        "source_url": "",
    }


def test_get_source_info_fallback_values():
    result = _get_source_info(
        {},
        {},
        fallback_title="Custom title",
        fallback_id="custom-id",
    )

    assert result == {
        "source_id": "custom-id",
        "source_title": "Custom title",
        "source_url": "",
    }


# load_documents


def test_load_documents_empty_directory(tmp_path):
    result = load_documents(str(tmp_path))

    assert result == []


def test_load_documents_avito_chunks(tmp_path):
    data = [
        {
            "chunk_id": "avito_1",
            "text": "Avito document text",
            "metadata": {
                "source_id": "source1",
                "source_title": "Avito article",
                "source_url": "https://example.com",
            },
        }
    ]

    write_json(tmp_path / "avito_rag_chunks_v1.json", data)

    result = load_documents(str(tmp_path))

    assert len(result) == 1
    assert result[0]["id"] == "avito_1"
    assert result[0]["text"] == "Avito document text"
    assert result[0]["metadata"]["source_type"] == "avito_public"
    assert result[0]["metadata"]["source_title"] == "Avito article"
    assert result[0]["metadata"]["source_id"] == "source1"


def test_load_documents_avito_default_metadata(tmp_path):
    write_json(
        tmp_path / "avito_rag_chunks_v1.json",
        [
            {
                "chunk_id": "avito_1",
                "text": "Some text",
            }
        ],
    )

    result = load_documents(str(tmp_path))

    assert len(result) == 1
    assert result[0]["metadata"]["source_type"] == "avito_public"
    assert result[0]["metadata"]["source_title"] == "Материалы AvitoTech"


def test_load_documents_github_chunks(tmp_path):
    data = [
        {
            "chunk_id": "github_1",
            "content": "GitHub content",
            "document_id": "repo1",
            "source_title": "GitHub article",
            "source_url": "https://github.com/example",
            "title": "Test title",
            "topic": "Python",
        }
    ]

    write_json(tmp_path / "github_chunks.json", data)

    result = load_documents(str(tmp_path))

    assert len(result) == 1

    doc = result[0]

    assert doc["id"] == "github_1"
    assert doc["text"] == "GitHub content"
    assert doc["metadata"]["source_type"] == "github_public_summary"
    assert doc["metadata"]["document_id"] == "repo1"
    assert doc["metadata"]["title"] == "Test title"
    assert doc["metadata"]["topic"] == "Python"
    assert doc["metadata"]["audience"] == "trainee"
    assert doc["metadata"]["content_type"] == "paraphrase"
    assert doc["metadata"]["confidence"] == "source_summary"


def test_load_documents_github_default_values(tmp_path):
    write_json(
        tmp_path / "github_chunks.json",
        [
            {
                "chunk_id": "github_1",
                "content": "GitHub content",
            }
        ],
    )

    result = load_documents(str(tmp_path))

    metadata = result[0]["metadata"]

    assert metadata["source_title"] == "Публичный материал GitHub"
    assert metadata["audience"] == "trainee"
    assert metadata["content_type"] == "paraphrase"
    assert metadata["confidence"] == "source_summary"
    assert metadata["document_id"] == ""


def test_load_documents_with_source_catalog(tmp_path):
    write_json(
        tmp_path / "source_catalog.json",
        [
            {
                "source_id": "doc1",
                "title": "Catalog title",
                "url": "https://catalog.com",
            }
        ],
    )

    write_json(
        tmp_path / "avito_rag_chunks_v1.json",
        [
            {
                "chunk_id": "avito_1",
                "text": "Document text",
                "metadata": {
                    "document_id": "doc1",
                },
            }
        ],
    )

    result = load_documents(str(tmp_path))

    assert result[0]["metadata"]["source_title"] == "Catalog title"
    assert result[0]["metadata"]["source_url"] == "https://catalog.com"


def test_load_documents_transcript(tmp_path):
    transcript = tmp_path / "design_system_transcript.txt"

    transcript.write_text(
        "First sentence. Second sentence.",
        encoding="utf-8",
    )

    result = load_documents(str(tmp_path))

    assert len(result) == 1

    doc = result[0]

    assert doc["id"] == "design_talk_1"
    assert doc["text"] == "First sentence. Second sentence."
    assert doc["metadata"]["source_type"] == "design_system_transcript"
    assert doc["metadata"]["confidence"] == "asr_transcript"
    assert doc["metadata"]["content_type"] == "transcript"
    assert doc["metadata"]["source_file"] == "design_system_transcript.txt"


def test_load_documents_transcript_split_into_chunks(tmp_path):
    transcript = tmp_path / "design_system_transcript.txt"

    transcript.write_text(
        ("A" * 600) + ". " + ("B" * 600) + ".",
        encoding="utf-8",
    )

    result = load_documents(str(tmp_path))

    assert len(result) == 2
    assert result[0]["id"] == "design_talk_1"
    assert result[1]["id"] == "design_talk_2"


def test_load_documents_empty_transcript(tmp_path):
    transcript = tmp_path / "design_system_transcript.txt"
    transcript.write_text("   \n\t  ", encoding="utf-8")

    result = load_documents(str(tmp_path))

    assert result == []


def test_load_documents_transcript_invalid_characters(tmp_path):
    transcript = tmp_path / "design_system_transcript.txt"
    transcript.write_bytes(b"First sentence.\xffSecond sentence.")

    result = load_documents(str(tmp_path))

    assert len(result) == 1
    assert "\ufffd" in result[0]["text"]


def test_load_documents_removes_duplicate_ids(tmp_path):
    write_json(
        tmp_path / "avito_rag_chunks_v1.json",
        [
            {
                "chunk_id": "duplicate",
                "text": "First version",
            },
            {
                "chunk_id": "duplicate",
                "text": "Second version",
            },
        ],
    )

    result = load_documents(str(tmp_path))

    assert len(result) == 1
    assert result[0]["text"] == "Second version"


def test_load_documents_removes_empty_text(tmp_path):
    write_json(
        tmp_path / "avito_rag_chunks_v1.json",
        [
            {
                "chunk_id": "empty",
                "text": "   ",
            },
            {
                "chunk_id": "valid",
                "text": "Valid text",
            },
        ],
    )

    result = load_documents(str(tmp_path))

    assert len(result) == 1
    assert result[0]["id"] == "valid"


def test_load_documents_metadata_none(tmp_path):
    write_json(
        tmp_path / "avito_rag_chunks_v1.json",
        [
            {
                "chunk_id": "avito_1",
                "text": "Document text",
                "metadata": None,
            }
        ],
    )

    result = load_documents(str(tmp_path))

    assert len(result) == 1
    assert result[0]["metadata"]["source_type"] == "avito_public"
