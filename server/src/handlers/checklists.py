"""HTTP endpoints for demo checklists."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.services.chat import DEMO_USER_ID
from src.services.checklists import (
    AssignedStepNotFoundError, get_user_checklists, set_user_step_completion,
)

router = APIRouter(prefix="/checklists", tags=["checklists"])


@router.get("")
async def get_checklists():
    # Передаём загрузку чек-листов сервису
    return await get_user_checklists(user_id=DEMO_USER_ID)


class StepCompletion(BaseModel):
    completed: bool


@router.patch("/steps/{step_id}")
async def set_step_completion(step_id: int, request: StepCompletion):
    try:
        return await set_user_step_completion(
            user_id=DEMO_USER_ID, step_id=step_id, completed=request.completed,
        )
    except AssignedStepNotFoundError as exc:
        # Преобразуем ошибку сервиса в понятный HTTP-ответ
        raise HTTPException(status_code=404, detail="Assigned step not found") from exc