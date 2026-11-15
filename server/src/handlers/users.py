"""Demo users exposed by the login selector."""

from fastapi import APIRouter
from sqlalchemy import select

from src.database import session_factory
from src.models import User

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("")
async def get_users():
    async with session_factory() as session:
        # В демо-авторизации показываем стажёров с назначенным бадди
        # и сотрудников, которые сами назначены бадди другим стажёрам.
        # Руководители, назначенные только через lead_id, в список входа не попадают.
        curator_ids_query = select(User.buddy_id).where(User.buddy_id.is_not(None))
        users_query = (
            select(User)
            .where(
                User.buddy_id.is_not(None)
                | User.user_id.in_(curator_ids_query)
            )
            .order_by(User.name)
        )

        users_result = await session.scalars(users_query)
        users = list(users_result)
        curator_ids = set(await session.scalars(curator_ids_query))

        result = []
        for user in users:
            is_intern = user.buddy_id is not None
            is_curator = user.user_id in curator_ids

            if is_curator and is_intern:
                role = "Стажёр / Куратор"
            elif is_curator:
                role = "Куратор"
            else:
                role = "Стажёр"

            result.append({
                "user_id": user.user_id,
                "name": user.name,
                "position": user.position,
                "role": role,
            })

        return result
