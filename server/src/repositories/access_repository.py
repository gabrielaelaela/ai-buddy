
"""Repository for mock access requests stored in JSON."""

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


DATA_FILE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "access_requests.json"
)

_lock = asyncio.Lock()


async def _read_data() -> dict:
    if not DATA_FILE.exists():
        return {"requests": []}

    with DATA_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


async def _write_data(data: dict) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

    temp_file = DATA_FILE.with_suffix(".tmp")

    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    temp_file.replace(DATA_FILE)



async def create_request(
    user_id: int,
    service: str,
) -> tuple[dict, bool]:
    async with _lock:
        data = await _read_data()

        # Ищем существующую заявку этого пользователя
        # на этот сервис.
        for request in data["requests"]:
            if (
                request["user_id"] == user_id
                and request["service"] == service
                and request["status"] in {"pending", "approved"}
            ):
                return request, False

        now = datetime.now(timezone.utc).isoformat()

        request = {
            "id": f"REQ-{uuid4().hex[:8].upper()}",
            "user_id": user_id,
            "service": service,
            "status": "pending",
            "created_at": now,
            "updated_at": now,
        }

        data["requests"].append(request)
        await _write_data(data)

        return request, True



async def get_request(
    request_id: str,
    user_id: int,
) -> dict | None:
    async with _lock:
        data = await _read_data()

        for request in data["requests"]:
            if (
                request["id"] == request_id
                and request["user_id"] == user_id
            ):
                return request

        return None


async def get_user_requests(user_id: int) -> list[dict]:
    async with _lock:
        data = await _read_data()

        return [
            request
            for request in data["requests"]
            if request["user_id"] == user_id
        ]
