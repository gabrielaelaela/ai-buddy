"""Curator dashboard API: assigned trainees, checklist progress and time-off requests."""
import os

import httpx
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from src.database import session_factory
from src.models import User
from src.services.checklists import get_user_checklists

router = APIRouter(prefix="/api/curator", tags=["curator"])


def time_off_url() -> str:
    return os.getenv("TIME_OFF_SERVICE_URL", "http://localhost:8001").rstrip("/")


@router.get("/dashboard")
async def get_dashboard(curator_id: int = Query(gt=0)):
    async with session_factory() as session:
        result = await session.scalars(
            select(User)
            .where(User.buddy_id == curator_id)
            .order_by(User.name)
        )
        trainees = list(result)
        if not trainees:
            raise HTTPException(
                status_code=403,
                detail="Панель куратора доступна только сотрудникам, назначенным бадди",
            )

    dashboard_trainees = []
    for trainee in trainees:
        checklists = await get_user_checklists(user_id=trainee.user_id)
        total_steps = sum(item["total"] for item in checklists)
        completed_steps = sum(item["completed"] for item in checklists)
        dashboard_trainees.append({
            "user_id": trainee.user_id,
            "name": trainee.name,
            "position": trainee.position,
            "department": trainee.department,
            "team": trainee.team,
            "relationship": [
                role for role, assigned_id in (("Бадди", trainee.buddy_id), ("Руководитель", trainee.lead_id))
                if assigned_id == curator_id
            ],
            "checklists": checklists,
            "total_steps": total_steps,
            "completed_steps": completed_steps,
            "progress": round(completed_steps / total_steps * 100) if total_steps else 0,
        })

    time_off_requests = []
    time_off_error = None
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(
                f"{time_off_url()}/api/time-off/requests",
                params={"reviewer_id": curator_id},
            )
            response.raise_for_status()
            time_off_requests = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        time_off_error = "Не удалось загрузить заявки на отгулы. Проверьте, запущен ли микросервис."

    trainee_names = {item["user_id"]: item["name"] for item in dashboard_trainees}
    for request in time_off_requests:
        request["employee_name"] = trainee_names.get(request["user_id"], "Стажёр")

    return {
        "curator_id": curator_id,
        "trainees": dashboard_trainees,
        "time_off_requests": time_off_requests,
        "time_off_error": time_off_error,
    }

