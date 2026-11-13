"""Checklist presentation and completion transactions."""
from datetime import datetime, timezone

from src.database import session_factory
from src.services.deadlines import calculate_deadline
from src.repositories.checklists import (
    get_assigned_checklists, get_assigned_step, upsert_step_progress,
)


class AssignedStepNotFoundError(Exception):
    pass


async def get_user_checklists(*, user_id: int) -> list[dict]:
    async with session_factory() as session:
        rows = await get_assigned_checklists(session, user_id=user_id)
        # Подготавливаем данные в формате, который ожидают карточки frontend
        result = {}
        for checklist, step, status, assigned_at in rows:
            item = result.setdefault(str(checklist.checklist_id), {
                "id": str(checklist.checklist_id), "title": checklist.name,
                "icon": checklist.icon_path, "steps": [],
            })
            if step is not None:
                item["steps"].append({
                    "id": str(step.step_id), "title": step.name,
                    "description": step.description,
                    # Дата назначения — начало срока; месяцы считаем календарными
                    "deadline": calculate_deadline(
                        assigned_at, step.duration_value, step.duration_unit,
                    ).isoformat(),
                    "status": status or "not_started",
                })
        # Процент рассчитываем по сохранённым отметкам выполнения
        for item in result.values():
            item["total"] = len(item["steps"])
            item["completed"] = sum(s["status"] == "completed" for s in item["steps"])
            item["percent"] = round(item["completed"] / item["total"] * 100) if item["total"] else 0
        return list(result.values())


async def set_user_step_completion(*, user_id: int, step_id: int, completed: bool) -> dict:
    # Проверку назначения и запись прогресса выполняем одной транзакцией
    async with session_factory.begin() as session:
        step = await get_assigned_step(session, user_id=user_id, step_id=step_id)
        if step is None:
            raise AssignedStepNotFoundError("Assigned step not found")
        status = "completed" if completed else "not_started"
        completed_at = datetime.now(timezone.utc) if completed else None
        await upsert_step_progress(
            session, user_id=user_id, step_id=step_id,
            status=status, completed_at=completed_at,
        )
    return {"id": str(step_id), "status": status}
