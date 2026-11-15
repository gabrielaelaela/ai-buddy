"""Agent-level US-03 scenarios (mocked model and mocked time-off REST API)."""

from datetime import date, timedelta
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from src.agent import rag, time_off


@pytest.fixture
def mock_time_off_api(monkeypatch):
    calls = []
    responses = []

    def handle(request):
        calls.append(request)
        if not responses:
            raise AssertionError(f"Unexpected HTTP request: {request}")
        return responses.pop(0)

    actual_client = httpx.AsyncClient
    transport = httpx.MockTransport(handle)
    monkeypatch.setattr(
        time_off.httpx, "AsyncClient",
        lambda **kwargs: actual_client(transport=transport, **kwargs),
    )
    return calls, responses


def planned_day():
    return time_off.today_moscow() + timedelta(days=5)


def select_prepare(date_iso):
    call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(
            name="prepare_time_off_request", arguments=f'{{"date":"{date_iso}"}}',
        ),
    )
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(
            tool_calls=[call], model_dump=lambda **kwargs: {
                "role": "assistant", "tool_calls": [call],
            },
        ))]
    )


@pytest.mark.asyncio
async def test_user_proposes_date_then_confirms_only_second_turn_posts(monkeypatch, mock_time_off_api):
    calls, responses = mock_time_off_api
    day = planned_day()
    responses.append(httpx.Response(200, json=[]))
    monkeypatch.setattr(rag, "retrieve", AsyncMock(return_value=[]))
    model_select = AsyncMock(side_effect=[select_prepare(day.isoformat())])
    monkeypatch.setattr(rag.client.chat.completions, "create", model_select)
    model_parse = AsyncMock(side_effect=AssertionError("Should not generate after preparation"))
    monkeypatch.setattr(rag.client.beta.chat.completions, "parse", model_parse)

    proposal = await rag.answer(f"Хочу отгул {day.isoformat()}", user_id=7)
    assert proposal["answer"] == time_off.confirmation_prompt(day)
    assert [r.method for r in calls] == ["GET"]
    model_parse.assert_not_awaited()
    history = [
        {"role": "user", "content": f"Хочу отгул {day.isoformat()}"},
        {"role": "assistant", "content": proposal["answer"]},
    ]
    responses.append(httpx.Response(201, json={
        "request_id": 123, "user_id": 7, "date": day.isoformat(), "status": "pending",
    }))
    completion = await rag.answer("Да, подтверждаю", history=history, user_id=7)
    assert "№123" in completion["answer"]
    assert "ожидает согласования" in completion["answer"]
    assert "http" not in completion["answer"]
    assert "ссылк" not in completion["answer"].lower()
    assert [r.method for r in calls] == ["GET", "POST"]
    model_select.assert_awaited_once()
    model_parse.assert_not_awaited()


@pytest.mark.asyncio
async def test_duplicate_is_reported_without_confirmation_prompt(monkeypatch, mock_time_off_api):
    calls, responses = mock_time_off_api
    day = planned_day()
    responses.append(httpx.Response(200, json=[{
        "request_id": 33, "user_id": 7, "date": day.isoformat(), "status": "approved",
    }]))
    monkeypatch.setattr(rag, "retrieve", AsyncMock(return_value=[]))
    monkeypatch.setattr(rag.client.chat.completions, "create", AsyncMock(return_value=select_prepare(day.isoformat())))
    monkeypatch.setattr(rag.client.beta.chat.completions, "parse", AsyncMock(side_effect=AssertionError))
    result = await rag.answer(f"Отгул {day.isoformat()}", user_id=7)
    assert "уже существует активная заявка" in result["answer"]
    assert [r.method for r in calls] == ["GET"]


@pytest.mark.asyncio
async def test_confirmation_cannot_reuse_old_prompt_after_other_turn(monkeypatch, mock_time_off_api):
    calls, _ = mock_time_off_api
    history = [
        {"role": "assistant", "content": time_off.confirmation_prompt(planned_day())},
        {"role": "user", "content": "Нет, не надо"},
        {"role": "assistant", "content": "Хорошо, не оформляю."},
    ]
    monkeypatch.setattr(rag, "retrieve", AsyncMock(return_value=[]))
    monkeypatch.setattr(rag.client.chat.completions, "create", AsyncMock(
        return_value=SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(tool_calls=None))])))
    monkeypatch.setattr(rag.client.beta.chat.completions, "parse", AsyncMock(
        return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            parsed=rag.GroundedAnswer(answer="Что делаем дальше?", used_chunk_ids=[])
        ))])))
    output = await rag.answer("да", history=history, user_id=7)
    assert output["answer"] == "Что делаем дальше?"
    assert calls == []


@pytest.mark.asyncio
async def test_without_date_agent_asks_for_date_without_api_call(monkeypatch, mock_time_off_api):
    calls, _ = mock_time_off_api
    monkeypatch.setattr(rag, "retrieve", AsyncMock(return_value=[]))
    monkeypatch.setattr(rag.client.chat.completions, "create", AsyncMock(
        return_value=SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(tool_calls=None))])))
    monkeypatch.setattr(rag.client.beta.chat.completions, "parse", AsyncMock(
        return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            parsed=rag.GroundedAnswer(answer="На какую дату хочешь оформить отгул?", used_chunk_ids=[])
        ))])))
    response = await rag.answer("Хочу отгул", user_id=7)
    assert "На какую дату" in response["answer"]
    assert calls == []


@pytest.mark.asyncio
async def test_status_query_uses_get_tool_and_passes_fresh_results_to_model(monkeypatch, mock_time_off_api):
    calls, responses = mock_time_off_api
    day = planned_day()
    responses.append(httpx.Response(200, json=[{
        "request_id": 99, "user_id": 7, "date": day.isoformat(), "status": "pending",
    }]))
    monkeypatch.setattr(rag, "retrieve", AsyncMock(return_value=[]))
    call = SimpleNamespace(id="call_status", function=SimpleNamespace(
        name="get_my_time_off_requests", arguments="{}"))
    first_message = SimpleNamespace(
        tool_calls=[call], model_dump=lambda **kwargs: {"role": "assistant", "tool_calls": []},
    )
    selection = AsyncMock(side_effect=[
        SimpleNamespace(choices=[SimpleNamespace(message=first_message)]),
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(tool_calls=None))]),
    ])
    monkeypatch.setattr(rag.client.chat.completions, "create", selection)
    parse = AsyncMock(return_value=SimpleNamespace(choices=[SimpleNamespace(
        message=SimpleNamespace(parsed=rag.GroundedAnswer(
            answer=f"Заявка №99 на {day.isoformat()} ожидает согласования.", used_chunk_ids=[]
        )),
    )]))
    monkeypatch.setattr(rag.client.beta.chat.completions, "parse", parse)

    result = await rag.answer("Какие у меня активные заявки?", user_id=7)
    assert "№99" in result["answer"]
    assert len(calls) == 1 and calls[0].method == "GET"
    assert calls[0].url.params["user_id"] == "7"
    context = parse.await_args.kwargs["messages"]
    tool_content = [m["content"] for m in context if m.get("role") == "tool"]
    assert any('"status": "pending"' in content for content in tool_content)


@pytest.mark.asyncio
@pytest.mark.parametrize("user_text,model_date,expected_date", [
    ("Хочу отгул в пятницу", "2026-11-27", date(2026, 11, 20)),
    ("Хочу отгул 10 февраля", "2026-02-10", date(2027, 2, 10)),
])
async def test_natural_date_is_normalized_before_confirmation_and_no_link(
    monkeypatch, mock_time_off_api, user_text, model_date, expected_date,
):
    calls, responses = mock_time_off_api
    monkeypatch.setattr(time_off, "today_moscow", lambda: date(2026, 11, 15))
    monkeypatch.setattr(rag, "today_moscow", lambda: date(2026, 11, 15))
    responses.append(httpx.Response(200, json=[]))
    monkeypatch.setattr(rag, "retrieve", AsyncMock(return_value=[]))
    monkeypatch.setattr(rag.client.chat.completions, "create", AsyncMock(
        return_value=select_prepare(model_date)))
    monkeypatch.setattr(rag.client.beta.chat.completions, "parse", AsyncMock(
        side_effect=AssertionError("No model response after preparation")))

    first = await rag.answer(user_text, user_id=7)
    assert first["answer"] == time_off.confirmation_prompt(expected_date)
    assert [r.method for r in calls] == ["GET"]

    responses.append(httpx.Response(201, json={
        "request_id": 52, "user_id": 7, "date": expected_date.isoformat(),
        "status": "pending",
    }))
    second = await rag.answer("да", history=[
        {"role": "user", "content": user_text},
        {"role": "assistant", "content": first["answer"]},
    ], user_id=7)
    assert "№52" in second["answer"]
    assert expected_date.year.__str__() in second["answer"]
    assert "ожидает согласования" in second["answer"]
    assert "http" not in second["answer"]
    assert json.loads(calls[-1].content)["date"] == expected_date.isoformat()
    assert [r.method for r in calls] == ["GET", "POST"]
