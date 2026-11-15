
from src.agent.rag import answer

from sqlalchemy import select

from src.database import session_factory
from src.models import User
from src.repositories.messages import create_message, get_user_messages
from src.repositories.users import get_user_by_id


class ChatUserNotFoundError(Exception):
    pass


async def get_chat_user(user_id: int) -> dict:
    async with session_factory() as session:
        user = await get_user_by_id(session, user_id=user_id)

        if user is None:
            raise ChatUserNotFoundError("User not found")

        # Роль стажёра определяется назначенным ему бадди.
        is_intern = user.buddy_id is not None

        # Куратор — сотрудник, который назначен бадди другим стажёрам.
        # Одного назначения как team lead недостаточно для входа в демо-авторизацию.
        is_curator = await session.scalar(
            select(User.user_id)
            .where(User.buddy_id == user.user_id)
            .limit(1)
        ) is not None

        if is_intern and is_curator:
            role = "Стажёр / Куратор"
        elif is_intern:
            role = "Стажёр"
        elif is_curator:
            role = "Куратор"
        else:
            role = None

        return {
            "user_id": str(user.user_id),
            "name": user.name,
            "position": user.position,
            "role": role,
        }


async def get_chat_history(user_id: int) -> list[dict]:
    async with session_factory.begin() as session:
        user = await session.scalar(
            select(User)
            .where(User.user_id == user_id)
            .with_for_update()
        )

        if user is None:
            raise ChatUserNotFoundError("User not found")

        messages = await get_user_messages(
            session,
            user_id=user_id,
            limit=None,
        )

        if not messages:
            first_name = user.name.strip().split()[0]

            buddy = (
                await get_user_by_id(session, user_id=user.buddy_id)
                if user.buddy_id is not None else None
            )

            lead = (
                await get_user_by_id(session, user_id=user.lead_id)
                if user.lead_id is not None else None
            )

            welcome = await create_message(
                session,
                user_id=user_id,
                content=(
                    f"Привет, {first_name}! Добро пожаловать в команду!\n\n"
                    f"Твоя команда: {user.team or 'Пока не назначена'}.\n"
                    f"Твоя должность: {user.position}.\n"
                    f"Твой бадди: {buddy.name if buddy else 'Пока не назначен'}.\n"
                    f"Твой руководитель: {lead.name if lead else 'Пока не назначен'}.\n\n"
                    "Я помогу пройти чек-листы, "
                    "разобраться в инструментах и найти нужные инструкции."
                ),
                role="assistant",
            )

            messages = [welcome]

        return [
            {
                "id": str(message.message_id),
                "text": message.content,
                "sources": message.sources,
                "role": message.role,
                "createdAt": message.created_at.isoformat(),
            }
            for message in messages
        ]


async def reply_to_message(content: str, user_id: int) -> dict:
    content = content.strip()

    if not content:
        raise ValueError("Message cannot be empty")

    # Загружаем историю выбранного пользователя
    async with session_factory() as session:
        user = await session.scalar(
            select(User).where(User.user_id == user_id)
        )

        if user is None:
            raise ChatUserNotFoundError("User not found")

        messages = await get_user_messages(
            session,
            user_id=user_id,
            limit=None,
        )

        history = [
            {
                "role": message.role,
                "content": message.content,
                "sources": message.sources or [],
            }
            for message in messages
            if message.role in {"user", "assistant"}
        ]

    # Передаём историю и ID выбранного пользователя в LLM
    result = await answer(
        question=content,
        history=history,
        user_id=user_id,
    )

    reply = result["answer"]
    sources = result["sources"]

    # Сохраняем сообщения в историю выбранного пользователя
    async with session_factory.begin() as session:
        user = await session.scalar(
            select(User)
            .where(User.user_id == user_id)
            .with_for_update()
        )

        if user is None:
            raise ChatUserNotFoundError("User not found")

        await create_message(
            session,
            user_id=user_id,
            content=content,
            role="user",
        )

        await create_message(
            session,
            user_id=user_id,
            content=reply,
            role="assistant",
            sources=sources,
        )

    return {
        "answer": reply,
        "sources": sources,
    }
