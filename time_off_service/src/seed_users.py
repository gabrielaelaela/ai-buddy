"""Load the same users and their buddy/lead relationships as AI Buddy, from a local JSON copy."""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import User

USERS_FILE = Path(__file__).resolve().parents[1] / "data" / "seed" / "users.json"


class SeedUser(BaseModel):
    # Source file has additional profile fields, but this service only needs IDs.
    model_config = ConfigDict(strict=True, extra="ignore")

    user_id: int = Field(gt=0)
    buddy_id: int | None = Field(default=None, gt=0)
    lead_id: int | None = Field(default=None, gt=0)


def read_users(path: Path = USERS_FILE) -> list[SeedUser]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("users.json must contain a list")

    users = [SeedUser.model_validate(item) for item in data]
    ids = {item.user_id for item in users}
    if len(ids) != len(users):
        raise ValueError("Duplicate user_id in users.json")
    for user in users:
        for relation, related_id in (("buddy_id", user.buddy_id), ("lead_id", user.lead_id)):
            if related_id is not None and (related_id == user.user_id or related_id not in ids):
                raise ValueError(f"Invalid {relation} for user {user.user_id}")
    return users


async def seed_users(session: AsyncSession, users: list[SeedUser]) -> None:
    """Idempotent two-pass seed, so managers may appear after employees in JSON."""
    for user in users:
        if await session.get(User, user.user_id) is None:
            session.add(User(user_id=user.user_id))
    await session.flush()

    for user in users:
        stored = await session.get(User, user.user_id)
        stored.buddy_id = user.buddy_id
        stored.lead_id = user.lead_id
    await session.flush()
