"""Load demo profiles without touching messages or progress."""

import json
import logging
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import session_factory
from src.models import User

logger = logging.getLogger(__name__)
USERS_FILE = Path(__file__).resolve().parents[1] / "data" / "seed" / "users.json"


class DemoUser(BaseModel):
    # Проверяем типы полей JSON и запрещаем неизвестные поля
    model_config = ConfigDict(extra="forbid", strict=True)

    user_id: int = Field(gt=0, le=9223372036854775807)
    name: str = Field(max_length=255)
    position: str = Field(max_length=255)
    department: str = Field(max_length=255)
    team: str | None = Field(default=None, max_length=255)
    buddy_id: int | None = Field(default=None, gt=0)
    lead_id: int | None = Field(default=None, gt=0)

    @field_validator("name", "position", "department")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value


def read_users(path: Path = USERS_FILE) -> list[DemoUser]:
    # Читаем JSON и проверяем структуру каждого профиля
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("users.json must contain a list")
    users = [DemoUser.model_validate(item) for item in data]
    # Проверяем уникальность ID и ссылки на пользователей из этого же файла
    ids = {user.user_id for user in users}
    if len(ids) != len(users):
        raise ValueError("Duplicate user_id in users.json")
    for user in users:
        for linked_id in (user.buddy_id, user.lead_id):
            if linked_id is not None and (linked_id == user.user_id or linked_id not in ids):
                raise ValueError(f"Invalid buddy/lead reference for user {user.user_id}")
    return users


async def import_users(session: AsyncSession, users: list[DemoUser]) -> None:
    """Upsert profiles, then references; the caller owns the transaction."""
    if not users:
        return
    # На время импорта исключаем одновременное изменение таблицы пользователей
    await session.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
    # Сначала создаём или обновляем профили без связей buddy и руководителя
    for user in users:
        profile = user.model_dump(exclude={"buddy_id", "lead_id"})
        statement = insert(User).values(**profile)
        await session.execute(statement.on_conflict_do_update(
            index_elements=[User.user_id],
            set_={key: getattr(statement.excluded, key) for key in profile if key != "user_id"},
        ))
    # Все профили уже существуют — теперь можно назначить связи между ними
    for user in users:
        await session.execute(update(User).where(User.user_id == user.user_id).values(
            buddy_id=user.buddy_id, lead_id=user.lead_id,
        ))
    # Сдвигаем генератор ID вперёд, учитывая номера, явно заданные в JSON
    await session.execute(text("""
        SELECT setval(
            pg_get_serial_sequence('users', 'user_id'),
            GREATEST(
                (SELECT MAX(user_id) FROM users),
                COALESCE(pg_sequence_last_value(
                    pg_get_serial_sequence('users', 'user_id')::regclass
                ), 1)
            ),
            true
        )
    """))


async def seed_demo_users() -> None:
    # Проверяем файл до записи и импортируем все профили одной транзакцией
    users = read_users()
    async with session_factory.begin() as session:
        await import_users(session, users)
    logger.info("Imported %s demo user profiles", len(users))
