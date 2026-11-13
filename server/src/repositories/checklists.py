"""Checklist and progress queries; callers own transactions."""
from datetime import datetime

from sqlalchemy import and_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Checklist, ChecklistStep, UserChecklist, UserStepProgress


async def get_assigned_checklists(
    session: AsyncSession, *, user_id: int,
) -> list[tuple[Checklist, ChecklistStep | None, str | None, datetime]]:
    # Получаем назначенные чек-листы, включая пустые, и прогресс пользователя
    rows = await session.execute(
        select(Checklist, ChecklistStep, UserStepProgress.status, UserChecklist.assigned_at)
        .join(UserChecklist, UserChecklist.checklist_id == Checklist.checklist_id)
        .outerjoin(ChecklistStep, ChecklistStep.checklist_id == Checklist.checklist_id)
        .outerjoin(UserStepProgress, and_(
            UserStepProgress.step_id == ChecklistStep.step_id,
            UserStepProgress.user_id == user_id,
        ))
        .where(UserChecklist.user_id == user_id)
        .order_by(Checklist.checklist_id, ChecklistStep.step_number)
    )
    return [(checklist, step, status, assigned_at) for checklist, step, status, assigned_at in rows]


async def get_assigned_step(
    session: AsyncSession, *, user_id: int, step_id: int,
) -> ChecklistStep | None:
    # Ищем шаг только среди чек-листов, назначенных этому пользователю
    return await session.scalar(
        select(ChecklistStep)
        .join(UserChecklist, UserChecklist.checklist_id == ChecklistStep.checklist_id)
        .where(ChecklistStep.step_id == step_id, UserChecklist.user_id == user_id)
    )


async def upsert_step_progress(
    session: AsyncSession, *, user_id: int, step_id: int,
    status: str, completed_at: datetime | None,
) -> None:
    # Создаём или обновляем отметку; commit выполняет сервис
    statement = insert(UserStepProgress).values(
        user_id=user_id, step_id=step_id, status=status, completed_at=completed_at,
    )
    await session.execute(statement.on_conflict_do_update(
        index_elements=[UserStepProgress.user_id, UserStepProgress.step_id],
        set_={"status": status, "completed_at": completed_at},
    ))
