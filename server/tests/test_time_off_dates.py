"""Natural Russian time-off dates: no LLM needed for calendar arithmetic."""

from datetime import date
import json

import httpx
import pytest

from src.agent import time_off, tools
from src.agent.time_off_dates import resolve_date_phrase


@pytest.mark.parametrize("today,phrase,expected", [
    (date(2026, 11, 15), "пятница", date(2026, 11, 20)),
    (date(2026, 11, 15), "хочу отгул в пятницу", date(2026, 11, 20)),
    (date(2026, 11, 20), "в пятницу", date(2026, 11, 20)),
    (date(2026, 11, 21), "на пятницу", date(2026, 11, 27)),
    (date(2026, 11, 15), "в следующую пятницу", date(2026, 11, 20)),
    (date(2026, 11, 16), "на следующую пятницу", date(2026, 11, 27)),
    (date(2026, 11, 15), "на понедельник", date(2026, 11, 16)),
    (date(2026, 11, 15), "в среду", date(2026, 11, 18)),
    (date(2026, 11, 15), "на субботу", date(2026, 11, 21)),
    (date(2026, 11, 15), "на воскресенье", date(2026, 11, 15)),
    (date(2026, 11, 15), "10 февраля", date(2027, 2, 10)),
    (date(2026, 2, 1), "10 февраля", date(2026, 2, 10)),
    (date(2026, 2, 10), "10 февраля", date(2026, 2, 10)),
    (date(2026, 2, 11), "10 февраля", date(2027, 2, 10)),
    (date(2026, 11, 15), "10-го февраля", date(2027, 2, 10)),
    (date(2026, 11, 15), "хочу 10 фев.", date(2027, 2, 10)),
    (date(2026, 11, 15), "10.02", date(2027, 2, 10)),
    (date(2026, 11, 15), "10/02/2028", date(2028, 2, 10)),
    (date(2026, 11, 15), "10 февраля 2028 года", date(2028, 2, 10)),
    (date(2026, 11, 15), "2026-12-10", date(2026, 12, 10)),
    (date(2026, 11, 15), "завтра", date(2026, 11, 16)),
    (date(2026, 11, 15), "послезавтра", date(2026, 11, 17)),
    (date(2026, 11, 15), "сегодня", date(2026, 11, 15)),
    (date(2026, 11, 15), "через 3 дня", date(2026, 11, 18)),
    (date(2026, 11, 15), "через неделю", date(2026, 11, 22)),
    (date(2025, 3, 1), "29 февраля", date(2028, 2, 29)),
    (date(2026, 11, 15), "10 февраля 2026", date(2026, 2, 10)),
])
def test_resolve_russian_dates(today, phrase, expected):
    assert resolve_date_phrase(phrase, today=today) == expected


@pytest.mark.parametrize("phrase", [
    "отгул", "в феврале", "31 февраля", "2026-02-31",
    "10 февраля или 12 февраля", "в пятницу или в понедельник",
    "завтра или послезавтра", "10.02 и 11.02",
    "10 или 12 февраля", "с 10 по 12 февраля", "10 и 11 февраля",
])
def test_ambiguous_or_missing_date_is_not_guessed(phrase):
    assert resolve_date_phrase(phrase, today=date(2026, 11, 15)) is None


@pytest.mark.asyncio
async def test_tool_prefers_user_wording_to_wrong_model_year(monkeypatch):
    calls = []
    def handle(request):
        calls.append(request)
        return httpx.Response(200, json=[])
    actual_client = httpx.AsyncClient
    monkeypatch.setattr(time_off.httpx, "AsyncClient", lambda **kwargs: actual_client(
        transport=httpx.MockTransport(handle), **kwargs))
    monkeypatch.setattr(time_off, "today_moscow", lambda: date(2026, 11, 15))

    result = await tools.execute_tool(
        "prepare_time_off_request", json.dumps({"date": "2026-02-10"}),
        user_id=17, user_message="хочу отгул 10 февраля",
    )
    assert result["date"] == "2027-02-10"
    assert result["status"] == "confirmation_required"
    assert "2027" in result["confirmation_message"]
    assert [r.method for r in calls] == ["GET"]


@pytest.mark.asyncio
async def test_tool_accepts_natural_wording_without_llm_date_calculation(monkeypatch):
    calls = []
    def handle(request):
        calls.append(request)
        return httpx.Response(200, json=[])
    actual_client = httpx.AsyncClient
    monkeypatch.setattr(time_off.httpx, "AsyncClient", lambda **kwargs: actual_client(
        transport=httpx.MockTransport(handle), **kwargs))
    monkeypatch.setattr(time_off, "today_moscow", lambda: date(2026, 11, 15))
    result = await tools.execute_tool(
        "prepare_time_off_request", json.dumps({"date": "в пятницу"}),
        user_id=17, user_message="пятница",
    )
    assert result["date"] == "2026-11-20"
    assert [r.method for r in calls] == ["GET"]


@pytest.mark.asyncio
async def test_tool_does_not_trust_model_if_user_gave_no_date(monkeypatch):
    calls = []
    real_client = httpx.AsyncClient
    monkeypatch.setattr(time_off.httpx, "AsyncClient", lambda **kwargs: real_client(
        transport=httpx.MockTransport(lambda req: calls.append(req)), **kwargs))
    result = await tools.execute_tool(
        "prepare_time_off_request", json.dumps({"date": "2027-02-10"}),
        user_id=17, user_message="хочу отгул",
    )
    assert result["code"] == "invalid_date"
    assert calls == []
