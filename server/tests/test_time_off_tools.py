"""US-03: agent tool integration, REST calls and server-enforced confirmation."""

import json
from datetime import date, timedelta

import httpx
import pytest

from src.agent import time_off, tools


@pytest.fixture
def rest(monkeypatch):
    requests = []
    results = []

    def handler(request: httpx.Request):
        requests.append(request)
        if not results:
            raise AssertionError(f"Unexpected API call: {request.method} {request.url}")
        return results.pop(0)

    transport = httpx.MockTransport(handler)
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        time_off.httpx, "AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    return requests, results


def request_data(user_id=42, request_id=10, day="2030-12-10", status="pending"):
    return {"request_id": request_id, "user_id": user_id, "date": day, "status": status}


def next_date(days=3):
    return (time_off.today_moscow() + timedelta(days=days)).isoformat()


def test_confirmation_marker_only_accepts_exact_previous_assistant_prompt():
    day = date(2030, 12, 10)
    prompt = time_off.confirmation_prompt(day)
    assert "10 декабря 2030" in prompt
    assert time_off.pending_confirmation_date([
        {"role": "user", "content": "на 10 декабря"},
        {"role": "assistant", "content": prompt},
    ]) == day
    assert time_off.pending_confirmation_date([
        {"role": "user", "content": prompt},
    ]) is None
    assert time_off.pending_confirmation_date([
        {"role": "assistant", "content": "Укажи дату"},
    ]) is None
    assert time_off.pending_confirmation_date([
        {"role": "assistant", "content": prompt},
        {"role": "user", "content": "Нет"},
    ]) is None
    assert time_off.pending_confirmation_date([
        {"role": "assistant", "content": prompt + " дополнительный текст"},
    ]) is None


@pytest.mark.parametrize("message", ["Да", "да!", "Подтверждаю", "Да, подтверждаю", "Оформляй", "ОК", "всё верно"])
def test_explicit_confirmation(message):
    assert time_off.is_explicit_confirmation(message)


@pytest.mark.parametrize("message", ["не подтверждаю", "нет", "Да, но завтра", "да, 30 ноября", "ок, а ещё", "", "может быть", "да нет"])
def test_not_confirmation(message):
    assert not time_off.is_explicit_confirmation(message)


@pytest.mark.asyncio
async def test_prepare_checks_duplicates_and_does_not_create(rest):
    captured, results = rest
    day = next_date()
    results.append(httpx.Response(200, json=[request_data(day=day, status="approved")]))
    result = await tools.execute_tool("prepare_time_off_request", json.dumps({"date": day}), user_id=42)
    assert result["code"] == "duplicate"
    assert len(captured) == 1 and captured[0].method == "GET"
    assert captured[0].url.params["user_id"] == "42"


@pytest.mark.asyncio
async def test_prepare_requires_confirmation_and_ignores_closed_requests(rest):
    captured, results = rest
    day = next_date()
    results.append(httpx.Response(200, json=[request_data(day=day, status="cancelled")]))
    result = await tools.execute_tool("prepare_time_off_request", json.dumps({"date": day}), user_id=42)
    assert result["status"] == "confirmation_required"
    assert result["confirmation_message"] == time_off.confirmation_prompt(date.fromisoformat(day))
    assert [r.method for r in captured] == ["GET"]


@pytest.mark.asyncio
async def test_prepare_checks_all_results_not_only_last_30(rest):
    captured, results = rest
    day = next_date()
    rows = [request_data(day="2035-01-01", request_id=i) for i in range(40)]
    rows.append(request_data(day=day, request_id=41))
    results.append(httpx.Response(200, json=rows))
    result = await time_off.prepare_time_off_request(user_id=42, date_iso=day)
    assert result["code"] == "duplicate"
    assert len(captured) == 1


@pytest.mark.asyncio
async def test_prepare_invalid_date_and_past_date_do_not_call_api(rest):
    captured, _ = rest
    assert (await time_off.prepare_time_off_request(user_id=42, date_iso="2026-02-31"))["code"] == "invalid_date"
    assert (await time_off.prepare_time_off_request(user_id=42, date_iso="2020-01-01"))["code"] == "past_date"
    assert captured == []


@pytest.mark.asyncio
@pytest.mark.parametrize("history,message,requested", [
    (None, "да", "2030-12-10"),
    ([{"role": "assistant", "content": time_off.confirmation_prompt(date(2030, 12, 10))}], "нет", "2030-12-10"),
    ([{"role": "assistant", "content": time_off.confirmation_prompt(date(2030, 12, 10))}], "да", "2030-12-11"),
    ([{"role": "assistant", "content": time_off.confirmation_prompt(date(2030, 12, 10))}], "да, но 11-го", "2030-12-10"),
])
async def test_create_rejects_without_matching_confirmation(rest, history, message, requested):
    captured, _ = rest
    result = await tools.execute_tool(
        "create_time_off_request", json.dumps({"date": requested}), user_id=42,
        history=history, user_message=message,
    )
    assert result["code"] == "confirmation_required"
    assert captured == []


@pytest.mark.asyncio
async def test_create_confirmed_date_posts_only_session_user_id(rest):
    captured, results = rest
    day = next_date()
    prompt = time_off.confirmation_prompt(date.fromisoformat(day))
    results.append(httpx.Response(201, json=request_data(user_id=42, day=day)))
    result = await tools.execute_tool(
        "create_time_off_request", json.dumps({"date": day}), user_id=42,
        history=[{"role": "assistant", "content": prompt}], user_message="Да, подтверждаю",
    )
    assert result["status"] == "pending"
    assert result["request_id"] == 10
    assert "url" not in result
    assert len(captured) == 1
    assert captured[0].method == "POST"
    assert json.loads(captured[0].content) == {"user_id": 42, "date": day}


@pytest.mark.asyncio
async def test_create_reports_racing_duplicate(rest):
    captured, results = rest
    day = next_date()
    results.append(httpx.Response(409, json={"detail": "An active request already exists for this date"}))
    result = await time_off.create_time_off_request(
        user_id=42, date_iso=day,
        history=[{"role": "assistant", "content": time_off.confirmation_prompt(date.fromisoformat(day))}],
        user_message="да",
    )
    assert result["code"] == "duplicate"
    assert len(captured) == 1


@pytest.mark.asyncio
async def test_get_my_requests_is_user_scoped_and_has_statuses_without_urls(rest):
    captured, results = rest
    results.append(httpx.Response(200, json=[
        request_data(status="pending"), request_data(request_id=11, status="rejected"),
        request_data(request_id=12, status="approved"),
    ]))
    output = await tools.execute_tool("get_my_time_off_requests", "{}", user_id=42)
    assert output["total"] == 3
    assert [r["active"] for r in output["requests"]] == [True, False, True]
    assert [r["status_label"] for r in output["requests"]] == [
        "ожидает согласования", "отклонена", "согласована"
    ]
    assert captured[0].url.params["user_id"] == "42"
    assert all("url" not in item for item in output["requests"])


@pytest.mark.asyncio
async def test_time_off_tool_rejects_any_user_id_in_arguments(rest):
    captured, _ = rest
    for name, args in [
        ("prepare_time_off_request", {"date": next_date(), "user_id": 7}),
        ("create_time_off_request", {"date": next_date(), "user_id": 7}),
        ("get_my_time_off_requests", {"user_id": 7}),
    ]:
        assert "error" in await tools.execute_tool(name, json.dumps(args), user_id=42)
    assert captured == []


@pytest.mark.asyncio
async def test_get_my_requests_api_unavailable(rest):
    captured, results = rest
    results.append(httpx.Response(503, json={"detail": "Maintenance"}))
    result = await time_off.get_my_time_off_requests(user_id=42)
    assert result["code"] == "unavailable"
    assert len(captured) == 1
