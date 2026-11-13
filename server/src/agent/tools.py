"""Read-only tools scoped to the user selected by the server."""
import json

from src.database import session_factory
from src.repositories.users import get_user_by_id
from src.services.checklists import get_user_checklists


TOOLS = [
    {"type": "function", "function": {
        "name": "get_my_profile",
        "description": "Получить актуальный профиль текущего пользователя: имя, должность, отдел, команда, бадди и руководитель. Вызывай для персональных вопросов. Не принимает user_id.",
        "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    }},
    {"type": "function", "function": {
        "name": "get_my_checklists",
        "description": "Получить назначенные текущему пользователю чек-листы со всеми шагами, description (инструкциями), статусами и датами дедлайнов. Вызывай для вопросов о его задачах, выполнении и конкретных пунктах. Не принимает user_id.",
        "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    }},
]


async def get_my_profile(*, user_id: int) -> dict:
    # user_id задаёт сервер, модель не может выбрать другого пользователя
    async with session_factory() as session:
        user = await get_user_by_id(session, user_id=user_id)
        if user is None:
            return {"error": "Current user not found"}
        buddy = await get_user_by_id(session, user_id=user.buddy_id) if user.buddy_id else None
        lead = await get_user_by_id(session, user_id=user.lead_id) if user.lead_id else None
        return {
            "name": user.name, "position": user.position,
            "department": user.department, "team": user.team,
            "buddy": buddy.name if buddy else None,
            "lead": lead.name if lead else None,
        }


async def get_my_checklists(*, user_id: int) -> dict:
    # Переиспользуем сервис сайта: описания, статусы и дедлайны берём из той же БД
    return {"checklists": await get_user_checklists(user_id=user_id), "deadline_timezone": "Europe/Moscow"}


async def execute_tool(name: str, arguments: str, *, user_id: int) -> dict:
    # Разрешены только две функции без аргументов и без произвольного SQL
    handlers = {"get_my_profile": get_my_profile, "get_my_checklists": get_my_checklists}
    if name not in handlers:
        return {"error": "Unknown tool"}
    try:
        params = json.loads(arguments)
    except (ValueError, TypeError):
        return {"error": "Tool arguments must be an empty JSON object"}
    if params != {}:
        return {"error": "This tool accepts no arguments"}
    return await handlers[name](user_id=user_id)
