
from unittest.mock import AsyncMock

import pytest

from src.services import access_service


@pytest.mark.asyncio
async def test_request_access_creates_request(monkeypatch):
    expected_request = {
        "id": "REQ-12345678",
        "user_id": 1,
        "service": "jira",
        "status": "pending",
    }

    create_mock = AsyncMock(
        return_value=(expected_request, True)
    )

    monkeypatch.setattr(
        access_service,
        "create_request",
        create_mock,
    )

    result = await access_service.request_access(
        user_id=1,
        service="jira",
    )

    assert result == {
        "request": expected_request,
        "created": True,
    }

    create_mock.assert_awaited_once_with(
        user_id=1,
        service="jira",
    )


@pytest.mark.asyncio
async def test_request_access_normalizes_service(monkeypatch):
    create_mock = AsyncMock(
        return_value=({"id": "REQ-12345678"}, True)
    )

    monkeypatch.setattr(
        access_service,
        "create_request",
        create_mock,
    )

    await access_service.request_access(
        user_id=1,
        service=" Jira ",
    )

    create_mock.assert_awaited_once_with(
        user_id=1,
        service="jira",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("user_id", [0, -1])
async def test_request_access_rejects_invalid_user_id(user_id):
    with pytest.raises(ValueError, match="Invalid user ID"):
        await access_service.request_access(
            user_id=user_id,
            service="jira",
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "service",
    [
        "gitlab",
        "github",
        "unknown",
        "",
    ],
)
async def test_request_access_rejects_unsupported_service(
    monkeypatch,
    service,
):
    create_mock = AsyncMock()

    monkeypatch.setattr(
        access_service,
        "create_request",
        create_mock,
    )

    with pytest.raises(access_service.UnsupportedServiceError):
        await access_service.request_access(
            user_id=1,
            service=service,
        )

    create_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_request_access_returns_existing_request(monkeypatch):
    existing_request = {
        "id": "REQ-12345678",
        "user_id": 1,
        "service": "jira",
        "status": "pending",
    }

    monkeypatch.setattr(
        access_service,
        "create_request",
        AsyncMock(return_value=(existing_request, False)),
    )

    result = await access_service.request_access(
        user_id=1,
        service="jira",
    )

    assert result["request"] == existing_request
    assert result["created"] is False


@pytest.mark.asyncio
async def test_get_access_request_status_returns_request(monkeypatch):
    expected = {"id": "REQ-12345678"}

    get_mock = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        access_service,
        "get_request",
        get_mock,
    )

    result = await access_service.get_access_request_status(
        user_id=1,
        request_id="REQ-12345678",
    )

    assert result == expected

    get_mock.assert_awaited_once_with(
        request_id="REQ-12345678",
        user_id=1,
    )


@pytest.mark.asyncio
async def test_get_access_request_status_raises_when_not_found(
    monkeypatch,
):
    monkeypatch.setattr(
        access_service,
        "get_request",
        AsyncMock(return_value=None),
    )

    with pytest.raises(
        access_service.AccessRequestNotFoundError,
        match="Access request not found",
    ):
        await access_service.get_access_request_status(
            user_id=1,
            request_id="REQ-UNKNOWN",
        )


@pytest.mark.asyncio
async def test_get_my_access_requests_returns_requests(monkeypatch):
    expected = [
        {"id": "REQ-12345678"},
        {"id": "REQ-87654321"},
    ]

    get_mock = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        access_service,
        "get_user_requests",
        get_mock,
    )

    result = await access_service.get_my_access_requests(
        user_id=1
    )

    assert result == expected
    get_mock.assert_awaited_once_with(1)


@pytest.mark.asyncio
async def test_get_my_access_requests_rejects_invalid_user_id():
    with pytest.raises(ValueError, match="Invalid user ID"):
        await access_service.get_my_access_requests(user_id=0)
