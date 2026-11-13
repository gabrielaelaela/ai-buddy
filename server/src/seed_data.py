"""Import demo users, checklists and assignments from JSON atomically."""
import json
import logging
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import session_factory
from src.models import Checklist, ChecklistStep, UserChecklist
from src.seed_users import read_users, import_users

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "seed"
logger = logging.getLogger(__name__)


class SeedRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SeedStep(SeedRecord):
    step_code: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=100)
    step_number: int = Field(gt=0, le=2147483647)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    duration_value: int = Field(gt=0, le=2147483647)
    duration_unit: Literal["day", "week", "month"]


class SeedChecklist(SeedRecord):
    type: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=30)
    name: str = Field(min_length=1, max_length=255)
    icon_name: str = Field(pattern=r"^[a-zA-Z0-9_-]+\.(svg|png|webp)$", max_length=248)
    steps: list[SeedStep]


class SeedAssignment(SeedRecord):
    user_id: int = Field(gt=0)
    checklist_type: str


def read_seed_data(data_dir: Path = DATA_DIR):
    # Проверяем все файлы и ссылки до начала записи в PostgreSQL
    users = read_users(data_dir / "users.json")
    checklists = TypeAdapter(list[SeedChecklist]).validate_python(
        json.loads((data_dir / "checklists.json").read_text(encoding="utf-8")),
    )
    assignments = TypeAdapter(list[SeedAssignment]).validate_python(
        json.loads((data_dir / "user_checklists.json").read_text(encoding="utf-8")),
    )
    types = {c.type for c in checklists}
    if len(types) != len(checklists):
        raise ValueError("Duplicate checklist type")
    codes = [s.step_code for c in checklists for s in c.steps]
    if len(set(codes)) != len(codes):
        raise ValueError("Duplicate step_code")
    for checklist in checklists:
        if not checklist.name.strip() or any(not s.name.strip() for s in checklist.steps):
            raise ValueError("Blank checklist or step name")
        if len({s.step_number for s in checklist.steps}) != len(checklist.steps):
            raise ValueError("Duplicate step_number")
    user_ids = {u.user_id for u in users}
    keys = [(a.user_id, a.checklist_type) for a in assignments]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate checklist assignment")
    if any(a.user_id not in user_ids or a.checklist_type not in types for a in assignments):
        raise ValueError("Unknown user or checklist in assignments")
    return users, checklists, assignments


async def import_seed_data(session: AsyncSession, users, checklists, assignments):
    # Сначала создаём профили, затем справочники и назначения
    await import_users(session, users)
    checklist_ids = {}
    for item in checklists:
        checklist = await session.scalar(select(Checklist).where(Checklist.type == item.type))
        if checklist is None:
            checklist = Checklist(type=item.type)
            session.add(checklist)
        checklist.name = item.name
        checklist.icon_path = f"/icons/{item.icon_name}"
        await session.flush()
        checklist_ids[item.type] = checklist.checklist_id
        for step_data in item.steps:
            step = await session.scalar(select(ChecklistStep).where(ChecklistStep.step_code == step_data.step_code))
            if step is not None and step.checklist_id != checklist.checklist_id:
                raise ValueError(f"Step code belongs to another checklist: {step_data.step_code}")
            if step is None:
                step = ChecklistStep(checklist_id=checklist.checklist_id)
                session.add(step)
            for name, value in step_data.model_dump().items():
                setattr(step, name, value)
    await session.flush()
    for assignment in assignments:
        # Не перезаписываем assigned_at: от него считаются дедлайны
        statement = insert(UserChecklist).values(
            user_id=assignment.user_id, checklist_id=checklist_ids[assignment.checklist_type],
        ).on_conflict_do_nothing(index_elements=[UserChecklist.user_id, UserChecklist.checklist_id])
        await session.execute(statement)


async def seed_demo_data():
    users, checklists, assignments = read_seed_data()
    # Ошибка любого этапа откатывает импорт всех трёх файлов
    async with session_factory.begin() as session:
        await import_seed_data(session, users, checklists, assignments)
    logger.info("Imported demo data: %s users, %s checklists, %s assignments", len(users), len(checklists), len(assignments))
