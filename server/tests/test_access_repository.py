
import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from src.repositories import access_repository as repository


@pytest.fixture
def data_file(tmp_path, monkeypatch):
    file = tmp_path / "access_requests.json"

    monkeypatch.setattr(repository, "DATA_FILE", file)

    return file


@pytest.mark.asyncio
async def test_create_request_creates_new_request(data_file):
    request, created = await repository.create_request(
        user_id=1,
        service="jira",
    )

    assert created is True
    assert request["user_id"] == 1
    assert request["service"] == "jira"
    assert request["status"] == "pending"
    assert re.fullmatch(r"REQ-[A-F0-9]{8}", request["id"])

    assert datetime.fromisoformat(request["created_at"])
    assert request["created_at"] == request["updated_at"]

    saved_data = json.loads(data_file.read_text(encoding="utf-8"))

    assert saved_data["requests"] == [request]


@pytest.mark.asyncio
async def test_create_request_returns_existing_pending_request(data_file):
    first, created_first = await repository.create_request(
        user_id=1,
        service="jira",
    )

    second, created_second = await repository.create_request(
        user_id=1,
        service="jira",
    )

    assert created_first is True
    assert created_second is False
    assert second == first


@pytest.mark.asyncio
async def test_create_request_returns_existing_approved_request(data_file):
    request, _ = await repository.create_request(
        user_id=1,
        service="jira",
    )

    data = json.loads(data_file.read_text(encoding="utf-8"))
    data["requests"][0]["status"] = "approved"

    data_file.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    existing, created = await repository.create_request(
        user_id=1,
        service="jira",
    )

    assert created is False
    assert existing["id"] == request["id"]
    assert existing["status"] == "approved"


@pytest.mark.asyncio
async def test_create_request_creates_new_request_after_rejection(data_file):
    first, _ = await repository.create_request(
        user_id=1,
        service="jira",
    )

    data = json.loads(data_file.read_text(encoding="utf-8"))
    data["requests"][0]["status"] = "rejected"

    data_file.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    second, created = await repository.create_request(
        user_id=1,
        service="jira",
    )

    assert created is True
    assert second["id"] != first["id"]
    assert second["status"] == "pending"


@pytest.mark.asyncio
async def test_create_request_separates_users(data_file):
    first, _ = await repository.create_request(
        user_id=1,
        service="jira",
    )

    second, created = await repository.create_request(
        user_id=2,
        service="jira",
    )

    assert created is True
    assert first["id"] != second["id"]
    assert second["user_id"] == 2


@pytest.mark.asyncio
async def test_create_request_separates_services(data_file):
    first, _ = await repository.create_request(
        user_id=1,
        service="jira",
    )

    second, created = await repository.create_request(
        user_id=1,
        service="confluence",
    )

    assert created is True
    assert first["id"] != second["id"]
    assert second["service"] == "confluence"


@pytest.mark.asyncio
async def test_get_request_returns_request_for_owner(data_file):
    request, _ = await repository.create_request(
        user_id=1,
        service="jira",
    )

    result = await repository.get_request(
        request_id=request["id"],
        user_id=1,
    )

    assert result == request


@pytest.mark.asyncio
async def test_get_request_does_not_return_another_users_request(data_file):
    request, _ = await repository.create_request(
        user_id=1,
        service="jira",
    )

    result = await repository.get_request(
        request_id=request["id"],
        user_id=2,
    )

    assert result is None


@pytest.mark.asyncio
async def test_get_request_returns_none_for_unknown_id(data_file):
    result = await repository.get_request(
        request_id="REQ-UNKNOWN",
        user_id=1,
    )

    assert result is None


@pytest.mark.asyncio
async def test_get_user_requests_returns_only_users_requests(data_file):
    first, _ = await repository.create_request(
        user_id=1,
        service="jira",
    )
    second, _ = await repository.create_request(
        user_id=1,
        service="confluence",
    )

    await repository.create_request(
        user_id=2,
        service="jira",
    )

    result = await repository.get_user_requests(user_id=1)

    assert result == [first, second]


@pytest.mark.asyncio
async def test_get_user_requests_returns_empty_list(data_file):
    result = await repository.get_user_requests(user_id=1)

    assert result == []


@pytest.mark.asyncio
async def test_repository_handles_missing_file(data_file):
    assert not data_file.exists()

    result = await repository.get_user_requests(user_id=1)

    assert result == []
