"""Инструменты демонстрационного сервиса отгулов текущего пользователя."""

from datetime import date, datetime
import os
from zoneinfo import ZoneInfo

import httpx


def today_moscow() -> date:
    return datetime.now(ZoneInfo("Europe/Moscow")).date()


def confirmation_question(day: str) -> str:
    return f"Подтверждаешь создание заявки на отгул на {date.fromisoformat(day):%d.%m.%Y}?"


async def _request(method: str, path: str = "", **kwargs) -> dict:
    base = os.getenv("TIME_OFF_SERVICE_URL", "http://127.0.0.1:8001").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.request(method, f"{base}/api/time-off/requests{path}", **kwargs)
        if response.is_error:
            return {"error": "Сервис отгулов отклонил запрос", "status_code": response.status_code,
                    "detail": response.json().get("detail")}
        return {"success": True, "data": response.json()}
    except (httpx.HTTPError, ValueError):
        return {"error": "Не удалось получить ответ сервиса отгулов. Попробуй позже."}


async def execute_time_off_tool(name: str, params: dict, *, user_id: int) -> dict:
    if name == "get_my_time_off_requests":
        if params:
            return {"error": "Инструмент не принимает аргументы"}
        result = await _request("GET", params={"user_id": user_id})
        if not result.get("success"):
            return result
        # Для просмотра оставляем неотменённые заявки на сегодня и будущие дни Москвы.
        today = today_moscow()
        result["data"] = [
            item for item in result["data"]
            if item["status"] != "cancelled" and date.fromisoformat(item["date"]) >= today
        ]
        return result

    if name == "cancel_time_off_request":
        request_id = params.get("request_id")
        if set(params) != {"request_id"} or type(request_id) is not int or request_id <= 0:
            return {"error": "Нужен положительный целочисленный request_id"}
        # Сначала получаем только свои заявки: чужие данные агенту не передаются.
        result = await _request("GET", params={"user_id": user_id})
        if not result.get("success"):
            return result
        request = next((item for item in result["data"] if item["request_id"] == request_id), None)
        if request is None:
            return {"error": "Заявка пользователя не найдена"}
        if request["status"] != "pending":
            return {"error": "Отменить можно только заявку, ожидающую рассмотрения"}
        return await _request("POST", f"/{request_id}/cancel", json={"user_id": user_id})

    day = params.get("date")
    try:
        if set(params) != {"date"} or not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
            raise ValueError
        if date.fromisoformat(day) < today_moscow():
            return {"error": "Нельзя оформить отгул на прошедшую дату"}
    except (ValueError, TypeError):
        return {"error": "Передай дату в формате YYYY-MM-DD"}

    # Проверяем дубликат и перед вопросом, и повторно перед отправкой.
    result = await _request("GET", params={"user_id": user_id})
    if not result.get("success"):
        return result
    existing = next((item for item in result["data"]
                     if item["date"] == day and item["status"] in {"pending", "approved"}), None)
    if existing:
        return {"already_exists": True, "request": existing}
    if name == "prepare_time_off_request":
        return {"confirmation_question": confirmation_question(day)}
    return await _request("POST", json={"user_id": user_id, "date": day})


