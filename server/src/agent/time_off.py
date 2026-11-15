"""Time-off REST client and durable, chat-history-based confirmation gate.

No pending requests are stored in RAM: the exact confirmation prompt is persisted
as an ordinary assistant message by the existing chat service. Only the user's
*next* explicit affirmative reply to that prompt can authorize the POST.
"""

from datetime import date, datetime
import logging
import os
import re
from zoneinfo import ZoneInfo

import httpx

from .time_off_dates import resolve_date_phrase

logger = logging.getLogger(__name__)

MOSCOW_TZ = ZoneInfo("Europe/Moscow")
MONTHS_GENITIVE = (
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
)
ACTIVE_STATUSES = {"pending", "approved"}
STATUS_LABELS = {
    "pending": "ожидает согласования",
    "approved": "согласована",
    "rejected": "отклонена",
    "cancelled": "отменена",
}
# Keep this message deterministic: it is our durable confirmation marker.
CONFIRMATION_RE = re.compile(
    r"Подтверждаешь оформление отгула на "
    r"\d{1,2} [а-я]+ \d{4} года \((\d{4}-\d{2}-\d{2})\)\?"
)
AFFIRMATIVE_RE = re.compile(
    r"(?:да|подтверждаю|да подтверждаю|верно|согласен|согласна|"
    r"ок|окей|хорошо|оформляй|создавай|всё верно|все верно)"
)


def today_moscow() -> date:
    return datetime.now(MOSCOW_TZ).date()


def parse_date(value: str) -> date | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def display_date(day: date) -> str:
    return f"{day.day} {MONTHS_GENITIVE[day.month - 1]} {day.year} года"


def confirmation_prompt(day: date) -> str:
    return f"Подтверждаешь оформление отгула на {display_date(day)} ({day.isoformat()})?"


def pending_confirmation_date(history: list[dict] | None) -> date | None:
    """A confirmation is valid only if it is the last assistant message."""
    if not history or history[-1].get("role") != "assistant":
        return None
    content = history[-1].get("content") or history[-1].get("text")
    if not isinstance(content, str):
        return None
    match = CONFIRMATION_RE.fullmatch(content.strip())
    if not match:
        return None
    day = parse_date(match.group(1))
    return day if day and content.strip() == confirmation_prompt(day) else None


def is_explicit_confirmation(message: str | None) -> bool:
    """No dates, changes, negations or compound requests accepted as consent."""
    return bool(isinstance(message, str) and AFFIRMATIVE_RE.fullmatch(
        " ".join(re.sub(r"[.!?,]+", " ", message.strip().casefold()).split())
    ))


def _api_base() -> str:
    return os.getenv("TIME_OFF_SERVICE_URL", "http://localhost:8001").rstrip("/")


async def _call_api(method: str, path: str, **kwargs) -> tuple[object | None, dict | None]:
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
            response = await client.request(method, f"{_api_base()}{path}", **kwargs)
        if response.status_code == 409:
            try:
                detail = response.json().get("detail", "")
            except (ValueError, AttributeError):
                detail = ""
            if "active request" in str(detail).lower():
                return None, {"error": "На эту дату уже существует активная заявка на отгул.", "code": "duplicate"}
            if "no assigned manager" in str(detail).lower():
                return None, {"error": "У тебя не назначен руководитель. Уточни это у HR.", "code": "no_manager"}
            return None, {"error": "Невозможно выполнить действие: конфликт статуса заявки.", "code": "conflict"}
        if response.status_code == 404:
            return None, {"error": "Пользователь или заявка не найдены в сервисе отгулов.", "code": "not_found"}
        if response.status_code == 422:
            return None, {"error": "Сервис отгулов отклонил параметры заявки.", "code": "invalid_request"}
        response.raise_for_status()
        return response.json(), None
    except (httpx.HTTPError, ValueError):
        logger.exception("Time-off API request failed: %s %s", method, path)
        return None, {"error": "Сервис отгулов сейчас недоступен. Попробуй позже.", "code": "unavailable"}


async def get_my_time_off_requests(*, user_id: int) -> dict:
    """Fetch only the current user's requests; no user_id from the LLM."""
    data, error = await _call_api(
        "GET", "/api/time-off/requests", params={"user_id": user_id}
    )
    if error:
        return error
    if not isinstance(data, list):
        return {"error": "Некорректный ответ сервиса отгулов.", "code": "bad_response"}
    # Keep the LLM context bounded; the service already orders newest first.
    requests = []
    for item in data[:30]:
        if not isinstance(item, dict) or item.get("user_id") != user_id:
            return {"error": "Некорректный ответ сервиса отгулов.", "code": "bad_response"}
        status = item.get("status")
        request_id = item.get("request_id")
        if status not in STATUS_LABELS or not isinstance(request_id, int):
            return {"error": "Некорректный ответ сервиса отгулов.", "code": "bad_response"}
        requests.append({
            "request_id": request_id,
            "date": item.get("date"),
            "status": status,
            "status_label": STATUS_LABELS[status],
            "active": status in ACTIVE_STATUSES,
        })
    return {"requests": requests, "total": len(data), "shown": len(requests)}


async def prepare_time_off_request(
    *, user_id: int, date_iso: str, user_message: str | None = None,
) -> dict:
    """Resolve the user's actual date, then check duplicates. Never POST here."""
    current_day = today_moscow()
    # Trust the user's own words over the LLM's conversion to ISO. This
    # prevents misdating "в пятницу" / "10 февраля" by the model.
    day = (resolve_date_phrase(user_message, today=current_day) if user_message else None)
    if day is None and not user_message:
        day = resolve_date_phrase(date_iso, today=current_day)
    if day is None:
        return {
            "error": "Укажи одну дату отгула, например «в пятницу», «10 февраля» или «2026-12-10».",
            "code": "invalid_date",
        }
    if day < today_moscow():
        return {"error": "Нельзя оформить отгул на прошедшую дату.", "code": "past_date"}
    # Check the entire response; the user-facing list tool truncates to 30 rows.
    data, error = await _call_api(
        "GET", "/api/time-off/requests", params={"user_id": user_id}
    )
    if error:
        return error
    if not isinstance(data, list):
        return {"error": "Некорректный ответ сервиса отгулов.", "code": "bad_response"}
    for item in data:
        if not isinstance(item, dict) or item.get("user_id") != user_id:
            return {"error": "Некорректный ответ сервиса отгулов.", "code": "bad_response"}
        if item.get("date") == day.isoformat() and item.get("status") in ACTIVE_STATUSES:
            return {
                "error": "На эту дату уже существует активная заявка на отгул.",
                "code": "duplicate",
                "request_id": item.get("request_id"),
                "status": item.get("status"),
            }
    return {
        "status": "confirmation_required",
        "date": day.isoformat(),
        "confirmation_message": confirmation_prompt(day),
        "note": "Заявка НЕ создана. Ожидаем явное подтверждение пользователя в следующем сообщении.",
    }


async def create_time_off_request(
    *, user_id: int, date_iso: str,
    history: list[dict] | None, user_message: str | None,
) -> dict:
    """Write only on a matching, unambiguous confirmation of last chat prompt."""
    day = parse_date(date_iso)
    pending = pending_confirmation_date(history)
    if not day or not pending or day != pending or not is_explicit_confirmation(user_message):
        return {
            "error": "Сначала необходимо показать конкретную дату и получить явное подтверждение пользователя.",
            "code": "confirmation_required",
        }
    if day < today_moscow():
        return {"error": "Нельзя оформить отгул на прошедшую дату.", "code": "past_date"}

    data, error = await _call_api(
        "POST", "/api/time-off/requests",
        json={"user_id": user_id, "date": day.isoformat()},
    )
    if error:
        return error
    if not isinstance(data, dict) or not isinstance(data.get("request_id"), int):
        return {"error": "Сервис вернул некорректный ответ о заявке.", "code": "bad_response"}
    return {
        "status": data.get("status"),
        "request_id": data["request_id"],
        "date": day.isoformat(),
    }


def creation_response(result: dict, day: date) -> str:
    if "error" in result:
        return result["error"]
    if result.get("status") != "pending":
        return "Не удалось подтвердить создание заявки. Проверь её статус в сервисе отгулов."
    return (
        f"Заявка №{result['request_id']} на отгул {display_date(day)} создана "
        f"и отправлена руководителю. Статус: ожидает согласования."
    )
