from src.agent.rag import answer
from src.repositories.messages import get_user_messages

"""Generate a demo reply and atomically persist both chat messages."""

from sqlalchemy import select

from src.database import session_factory
from src.models import User
from src.repositories.messages import create_message, get_user_messages
from src.repositories.users import get_user_by_id

# Пока все тестировщики общаются от имени Анны
DEMO_USER_ID = 1


class ChatUserNotFoundError(Exception):
    pass


async def get_chat_user() -> dict:
    # Получаем данные текущего тестового пользователя
    async with session_factory() as session:
        user = await get_user_by_id(session, user_id=DEMO_USER_ID)

        if user is None:
            raise ChatUserNotFoundError("Demo user not found")

        return {
            "user_id": str(user.user_id),
            "name": user.name,
            "position": user.position,
        }


async def get_chat_history() -> list[dict]:
    """Return demo history in the format consumed by the chat UI."""
    async with session_factory.begin() as session:
        # Блокируем профиль до конца транзакции, чтобы вкладки не создали дубликаты
        user = await session.scalar(
            select(User).where(User.user_id == DEMO_USER_ID).with_for_update()
        )
        if user is None:
            raise ChatUserNotFoundError("Demo user not found")
        # Для MVP получаем всю историю от старых сообщений к новым
        messages = await get_user_messages(session, user_id=DEMO_USER_ID, limit=None)
        # Первое приветствие сохраняем только для пустой переписки
        if not messages:
            first_name = user.name.strip().split()[0]
            # Получаем имена buddy и руководителя по ссылкам из профиля
            buddy = await get_user_by_id(session, user_id=user.buddy_id) if user.buddy_id is not None else None
            lead = await get_user_by_id(session, user_id=user.lead_id) if user.lead_id is not None else None
            welcome = await create_message(
                session,
                user_id=DEMO_USER_ID,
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
        # Преобразуем записи БД в формат сообщений frontend
        return [
            {
                "id": str(message.message_id),
                "text": message.content,
                # Возвращаем сохранённые источники после перезагрузки страницы
                "sources": message.sources,
                "role": message.role,
                "createdAt": message.created_at.isoformat(),
            }
            for message in messages
        ]


async def reply_to_message(content: str) -> dict:
    content = content.strip()

    if not content:
        raise ValueError("Message cannot be empty")

    # 1. Загружаем предыдущую историю из PostgreSQL
    async with session_factory() as session:
        user = await session.scalar(
            select(User).where(User.user_id == DEMO_USER_ID)
        )

        if user is None:
            raise ChatUserNotFoundError("Demo user not found")

        messages = await get_user_messages(
            session,
            user_id=DEMO_USER_ID,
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

    # 2. Передаём историю в LLM
    result = answer(
        question=content,
        history=history,
    )

    reply = result["answer"]
    sources = result["sources"]

    # 3. Сохраняем новый вопрос и ответ
    async with session_factory.begin() as session:
        user = await session.scalar(
            select(User)
            .where(User.user_id == DEMO_USER_ID)
            .with_for_update()
        )

        if user is None:
            raise ChatUserNotFoundError("Demo user not found")

        await create_message(
            session,
            user_id=DEMO_USER_ID,
            content=content,
            role="user",
        )

        await create_message(
            session,
            user_id=DEMO_USER_ID,
            content=reply,
            role="assistant",
            sources=sources,
        )

    return {
        "answer": reply,
        "sources": sources,
    }