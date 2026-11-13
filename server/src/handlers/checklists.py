
"""HTTP endpoints for user checklists."""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from src.services.checklists import (
    AssignedStepNotFoundError,
    get_user_checklists,
    set_user_step_completion,
)

router = APIRouter(prefix="/checklists", tags=["checklists"])


@router.get("")
async def get_checklists(user_id: int = Query(gt=0)):
    return await get_user_checklists(user_id=user_id)


class StepCompletion(BaseModel):
    completed: bool


@router.patch("/steps/{step_id}")
async def set_step_completion(
    step_id: int,
    request: StepCompletion,
    user_id: int = Query(gt=0),
):
    try:
        return await set_user_step_completion(
            user_id=user_id,
            step_id=step_id,
            completed=request.completed,
        )
    except AssignedStepNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail="Assigned step not found",
        ) from exc
