
from datetime import date
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

import src.agent.time_off as time_off_tools


# ---------------------------------------------------------------------
# Общие данные
# ---------------------------------------------------------------------

USER_ID = 1
TODAY = date(2026, 11, 16)


def make_request(
    request_id=1,
    request_date="2026-11-20",
    status="pending",
    user_id=USER_ID,
):
    return {
        "request_id": request_id,
        "user_id": user_id,
        "date": request_date,
        "status": status,
    }


@pytest.fixture
def mock_today(monkeypatch):
    monkeypatch.setattr(
        time_off_tools,
        "today_moscow",
        lambda: TODAY,
    )


@pytest.fixture
def mock_request(monkeypatch):
    request = AsyncMock()
    monkeypatch.setattr(time_off_tools, "_request", request)
    return request


# ---------------------------------------------------------------------
# today_moscow
# ---------------------------------------------------------------------

def test_today_moscow_returns_date():
    result = time_off_tools.today_moscow()

    assert isinstance(result, date)


# ---------------------------------------------------------------------
# confirmation_question
# ---------------------------------------------------------------------

def test_confirmation_question_formats_date():
    result = time_off_tools.confirmation_question("2026-11-20")

    assert result == (
        "Подтверждаешь создание заявки на отгул на 20.11.2026?"
    )


def test_confirmation_question_invalid_date():
    with pytest.raises(ValueError):
        time_off_tools.confirmation_question("invalid-date")


# ---------------------------------------------------------------------
# _request
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_request_returns_success(monkeypatch):
    response = MagicMock()
    response.is_error = False
    response.json.return_value = {"result": "ok"}

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

    class FakeAsyncClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return client

        async def __aexit__(self, *args):
            pass

    monkeypatch.setattr(
        time_off_tools.httpx,
        "AsyncClient",
        FakeAsyncClient,
    )

    result = await time_off_tools._request("GET")

    assert result == {
        "success": True,
        "data": {"result": "ok"},
    }

    client.request.assert_awaited_once()


@pytest.mark.asyncio
async def test_request_returns_http_error(monkeypatch):
    response = MagicMock()
    response.is_error = True
    response.status_code = 400
    response.json.return_value = {"detail": "Invalid request"}

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

    class FakeAsyncClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return client

        async def __aexit__(self, *args):
            pass

    monkeypatch.setattr(
        time_off_tools.httpx,
        "AsyncClient",
        FakeAsyncClient,
    )

    result = await time_off_tools._request("GET")

    assert result == {
        "error": "Сервис отгулов отклонил запрос",
        "status_code": 400,
        "detail": "Invalid request",
    }


@pytest.mark.asyncio
async def test_request_returns_network_error(monkeypatch):
    class FakeAsyncClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            raise httpx.ConnectError("Connection failed")

        async def __aexit__(self, *args):
            pass

    monkeypatch.setattr(
        time_off_tools.httpx,
        "AsyncClient",
        FakeAsyncClient,
    )

    result = await time_off_tools._request("GET")

    assert result == {
        "error": (
            "Не удалось получить ответ сервиса отгулов. "
            "Попробуй позже."
        )
    }


@pytest.mark.asyncio
async def test_request_returns_error_on_invalid_json(monkeypatch):
    response = MagicMock()
    response.is_error = False
    response.json.side_effect = ValueError("Invalid JSON")

    client = MagicMock()
    client.request = AsyncMock(return_value=response)

    class FakeAsyncClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return client

        async def __aexit__(self, *args):
            pass

    monkeypatch.setattr(
        time_off_tools.httpx,
        "AsyncClient",
        FakeAsyncClient,
    )

    result = await time_off_tools._request("GET")

    assert "error" in result


# ---------------------------------------------------------------------
# get_my_time_off_requests
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_my_time_off_requests_returns_future_requests(
    mock_request,
    mock_today,
):
    mock_request.return_value = {
        "success": True,
        "data": [
            make_request(1, "2026-11-10", "pending"),
            make_request(2, "2026-11-16", "pending"),
            make_request(3, "2026-11-20", "approved"),
            make_request(4, "2026-11-25", "cancelled"),
        ],
    }

    result = await time_off_tools.execute_time_off_tool(
        "get_my_time_off_requests",
        {},
        user_id=USER_ID,
    )

    assert result["success"] is True
    assert [item["request_id"] for item in result["data"]] == [2, 3]

    mock_request.assert_awaited_once_with(
        "GET",
        params={"user_id": USER_ID},
    )


@pytest.mark.asyncio
async def test_get_my_time_off_requests_returns_empty_list(
    mock_request,
    mock_today,
):
    mock_request.return_value = {
        "success": True,
        "data": [
            make_request(1, "2026-11-10"),
            make_request(2, "2026-11-16", "cancelled"),
        ],
    }

    result = await time_off_tools.execute_time_off_tool(
        "get_my_time_off_requests",
        {},
        user_id=USER_ID,
    )

    assert result == {
        "success": True,
        "data": [],
    }


@pytest.mark.asyncio
async def test_get_my_time_off_requests_rejects_arguments():
    result = await time_off_tools.execute_time_off_tool(
        "get_my_time_off_requests",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert result == {
        "error": "Инструмент не принимает аргументы"
    }


@pytest.mark.asyncio
async def test_get_my_time_off_requests_propagates_service_error(
    mock_request,
):
    expected = {"error": "Service unavailable"}

    mock_request.return_value = expected

    result = await time_off_tools.execute_time_off_tool(
        "get_my_time_off_requests",
        {},
        user_id=USER_ID,
    )

    assert result == expected


# ---------------------------------------------------------------------
# cancel_time_off_request
# ---------------------------------------------------------------------

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "params",
    [
        {},
        {"request_id": 0},
        {"request_id": -1},
        {"request_id": "1"},
        {"request_id": 1.5},
        {"request_id": True},
        {"request_id": 1, "extra": "value"},
    ],
)
async def test_cancel_time_off_request_rejects_invalid_id(params):
    result = await time_off_tools.execute_time_off_tool(
        "cancel_time_off_request",
        params,
        user_id=USER_ID,
    )

    assert result == {
        "error": "Нужен положительный целочисленный request_id"
    }


@pytest.mark.asyncio
async def test_cancel_time_off_request_success(mock_request):
    mock_request.side_effect = [
        {
            "success": True,
            "data": [
                make_request(10, "2026-11-20", "pending"),
            ],
        },
        {
            "success": True,
            "data": {"status": "cancelled"},
        },
    ]

    result = await time_off_tools.execute_time_off_tool(
        "cancel_time_off_request",
        {"request_id": 10},
        user_id=USER_ID,
    )

    assert result == {
        "success": True,
        "data": {"status": "cancelled"},
    }

    assert mock_request.await_count == 2

    mock_request.assert_any_await(
        "GET",
        params={"user_id": USER_ID},
    )

    mock_request.assert_any_await(
        "POST",
        "/10/cancel",
        json={"user_id": USER_ID},
    )


@pytest.mark.asyncio
async def test_cancel_time_off_request_not_found(mock_request):
    mock_request.return_value = {
        "success": True,
        "data": [
            make_request(20),
        ],
    }

    result = await time_off_tools.execute_time_off_tool(
        "cancel_time_off_request",
        {"request_id": 10},
        user_id=USER_ID,
    )

    assert result == {
        "error": "Заявка пользователя не найдена"
    }

    assert mock_request.await_count == 1



@pytest.mark.asyncio
async def test_cancel_time_off_request_only_own_requests(mock_request):
    mock_request.return_value = {
        "success": True,
        "data": [],
    }

    result = await time_off_tools.execute_time_off_tool(
        "cancel_time_off_request",
        {"request_id": 10},
        user_id=USER_ID,
    )

    assert result == {
        "error": "Заявка пользователя не найдена"
    }

    mock_request.assert_awaited_once_with(
        "GET",
        params={"user_id": USER_ID},
    )



@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status",
    ["approved", "rejected", "cancelled"],
)
async def test_cancel_time_off_request_rejects_non_pending_status(
    mock_request,
    status,
):
    mock_request.return_value = {
        "success": True,
        "data": [
            make_request(10, status=status),
        ],
    }

    result = await time_off_tools.execute_time_off_tool(
        "cancel_time_off_request",
        {"request_id": 10},
        user_id=USER_ID,
    )

    assert result == {
        "error": (
            "Отменить можно только заявку, "
            "ожидающую рассмотрения"
        )
    }

    assert mock_request.await_count == 1


@pytest.mark.asyncio
async def test_cancel_time_off_request_propagates_get_error(
    mock_request,
):
    expected = {"error": "Service unavailable"}
    mock_request.return_value = expected

    result = await time_off_tools.execute_time_off_tool(
        "cancel_time_off_request",
        {"request_id": 10},
        user_id=USER_ID,
    )

    assert result == expected
    assert mock_request.await_count == 1


# ---------------------------------------------------------------------
# prepare_time_off_request
# ---------------------------------------------------------------------

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "params",
    [
        {},
        {"date": "16.11.2026"},
        {"date": "2026-11-16T00:00:00"},
        {"date": "2026-2-1"},
        {"date": "invalid"},
        {"date": None},
        {"date": 123},
        {"date": "2026-11-20", "extra": "value"},
    ],
)
async def test_prepare_time_off_request_rejects_invalid_date(
    params,
    mock_today,
    mock_request,
):
    result = await time_off_tools.execute_time_off_tool(
        "prepare_time_off_request",
        params,
        user_id=USER_ID,
    )

    assert result == {
        "error": "Передай дату в формате YYYY-MM-DD"
    }

    mock_request.assert_not_awaited()


@pytest.mark.asyncio
async def test_prepare_time_off_request_rejects_past_date(
    mock_today,
    mock_request,
):
    result = await time_off_tools.execute_time_off_tool(
        "prepare_time_off_request",
        {"date": "2026-11-15"},
        user_id=USER_ID,
    )

    assert result == {
        "error": "Нельзя оформить отгул на прошедшую дату"
    }

    mock_request.assert_not_awaited()


@pytest.mark.asyncio
async def test_prepare_time_off_request_accepts_today(
    mock_request,
    mock_today,
):
    mock_request.return_value = {
        "success": True,
        "data": [],
    }

    result = await time_off_tools.execute_time_off_tool(
        "prepare_time_off_request",
        {"date": "2026-11-16"},
        user_id=USER_ID,
    )

    assert result == {
        "confirmation_question": (
            "Подтверждаешь создание заявки на отгул на 16.11.2026?"
        )
    }


@pytest.mark.asyncio
async def test_prepare_time_off_request_returns_confirmation(
    mock_request,
    mock_today,
):
    mock_request.return_value = {
        "success": True,
        "data": [],
    }

    result = await time_off_tools.execute_time_off_tool(
        "prepare_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert result == {
        "confirmation_question": (
            "Подтверждаешь создание заявки на отгул на 20.11.2026?"
        )
    }

    mock_request.assert_awaited_once_with(
        "GET",
        params={"user_id": USER_ID},
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status",
    ["pending", "approved"],
)
async def test_prepare_time_off_request_detects_duplicate(
    mock_request,
    mock_today,
    status,
):
    existing = make_request(
        10,
        "2026-11-20",
        status,
    )

    mock_request.return_value = {
        "success": True,
        "data": [existing],
    }

    result = await time_off_tools.execute_time_off_tool(
        "prepare_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert result == {
        "already_exists": True,
        "request": existing,
    }


@pytest.mark.asyncio
async def test_prepare_time_off_request_ignores_cancelled_duplicate(
    mock_request,
    mock_today,
):
    mock_request.return_value = {
        "success": True,
        "data": [
            make_request(10, "2026-11-20", "cancelled"),
        ],
    }

    result = await time_off_tools.execute_time_off_tool(
        "prepare_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert "confirmation_question" in result


@pytest.mark.asyncio
async def test_prepare_time_off_request_propagates_service_error(
    mock_request,
    mock_today,
):
    expected = {"error": "Service unavailable"}
    mock_request.return_value = expected

    result = await time_off_tools.execute_time_off_tool(
        "prepare_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert result == expected


# ---------------------------------------------------------------------
# create_time_off_request
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_time_off_request_success(
    mock_request,
    mock_today,
):
    mock_request.side_effect = [
        {
            "success": True,
            "data": [],
        },
        {
            "success": True,
            "data": make_request(
                10,
                "2026-11-20",
                "pending",
            ),
        },
    ]

    result = await time_off_tools.execute_time_off_tool(
        "create_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert result["success"] is True
    assert result["data"]["request_id"] == 10

    assert mock_request.await_count == 2

    mock_request.assert_any_await(
        "POST",
        json={
            "user_id": USER_ID,
            "date": "2026-11-20",
        },
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status",
    ["pending", "approved"],
)
async def test_create_time_off_request_detects_duplicate(
    mock_request,
    mock_today,
    status,
):
    existing = make_request(
        10,
        "2026-11-20",
        status,
    )

    mock_request.return_value = {
        "success": True,
        "data": [existing],
    }

    result = await time_off_tools.execute_time_off_tool(
        "create_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert result == {
        "already_exists": True,
        "request": existing,
    }

    assert mock_request.await_count == 1



@pytest.mark.asyncio
async def test_create_time_off_request_rechecks_duplicate_before_post(
    mock_request,
    mock_today,
):
    existing = make_request(
        15,
        "2026-11-20",
        "approved",
    )

    # Предварительная проверка при подготовке заявки.
    mock_request.return_value = {
        "success": True,
        "data": [],
    }

    prepare_result = await time_off_tools.execute_time_off_tool(
        "prepare_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert "confirmation_question" in prepare_result

    # Между подготовкой и подтверждением заявка уже появилась.
    mock_request.return_value = {
        "success": True,
        "data": [existing],
    }

    create_result = await time_off_tools.execute_time_off_tool(
        "create_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert create_result == {
        "already_exists": True,
        "request": existing,
    }

    # В обоих случаях выполняется GET, POST не выполняется.
    assert mock_request.await_count == 2

    mock_request.assert_any_await(
        "GET",
        params={"user_id": USER_ID},
    )



@pytest.mark.asyncio
async def test_create_time_off_request_propagates_get_error(
    mock_request,
    mock_today,
):
    expected = {"error": "Service unavailable"}
    mock_request.return_value = expected

    result = await time_off_tools.execute_time_off_tool(
        "create_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert result == expected
    assert mock_request.await_count == 1


@pytest.mark.asyncio
async def test_create_time_off_request_propagates_post_error(
    mock_request,
    mock_today,
):
    expected = {"error": "Service unavailable"}

    mock_request.side_effect = [
        {
            "success": True,
            "data": [],
        },
        expected,
    ]

    result = await time_off_tools.execute_time_off_tool(
        "create_time_off_request",
        {"date": "2026-11-20"},
        user_id=USER_ID,
    )

    assert result == expected
    assert mock_request.await_count == 2
