
from fastapi import APIRouter
from sqlalchemy import select

from src.database import session_factory
from src.models import User

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("")
async def get_users():
    async with session_factory() as session:
        # Получаем пользователей, у которых есть назначенный buddy
        interns_query = select(User.user_id).where(
            User.buddy_id.is_not(None)
        )

        # Получаем пользователей, которые являются buddy
        # хотя бы для одного сотрудника
        curators_query = select(User.buddy_id).where(
            User.buddy_id.is_not(None)
        ).distinct()

        users_result = await session.scalars(
            select(User).where(
                User.user_id.in_(interns_query)
                | User.user_id.in_(curators_query)
            ).order_by(User.name)
        )

        users = list(users_result)

        # Собираем ID кураторов
        curator_ids = set(
            await session.scalars(curators_query)
        )

        result = []

        for user in users:
            is_intern = user.buddy_id is not None
            is_curator = user.user_id in curator_ids

            if is_intern and is_curator:
                role = "Стажёр / Куратор"
            elif is_intern:
                role = "Стажёр"
            else:
                role = "Куратор"

            result.append({
                "user_id": user.user_id,
                "name": user.name,
                "position": user.position,
                "role": role,
            })

        return result
