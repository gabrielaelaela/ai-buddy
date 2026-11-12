"""User creation and lookup queries."""

from sqlalchemy.ext.asyncio import AsyncSession

from src.models import User


async def create_user(
    session: AsyncSession,
    *,
    name: str,
    position: str,
    department: str,
    team: str | None = None,
    buddy_id: int | None = None,
    lead_id: int | None = None,
) -> User:
    """Insert a user and load its generated ID without committing.

    Buddy and lead, when supplied, must exist. Database errors propagate to
    the caller, which is responsible for rolling back the transaction.
    """
    for field, value in (
        ("name", name), ("position", position), ("department", department)
    ):
        if not value.strip():
            raise ValueError(f"{field} must not be blank")

    user = User(
        name=name,
        position=position,
        department=department,
        team=team,
        buddy_id=buddy_id,
        lead_id=lead_id,
    )
    session.add(user)
    await session.flush()
    return user


async def get_user_by_id(session: AsyncSession, *, user_id: int) -> User | None:
    """Return the user with this primary key, or None if not found."""
    return await session.get(User, user_id)
