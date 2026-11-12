"""Generate a demo reply and atomically persist both chat messages."""

from src.database import session_factory
from src.repositories.messages import create_message, get_user_messages
from src.repositories.users import get_user_by_id

# Пока все тестировщики общаются от имени Анны
DEMO_USER_ID = 1


class ChatUserNotFoundError(Exception):
    pass


async def get_chat_history() -> list[dict]:
    """Return demo history in the format consumed by the chat UI."""
    async with session_factory() as session:
        # Проверяем, что тестовый пользователь загружен в БД
        if await get_user_by_id(session, user_id=DEMO_USER_ID) is None:
            raise ChatUserNotFoundError("Demo user not found")
        # Для MVP получаем всю историю от старых сообщений к новым
        messages = await get_user_messages(session, user_id=DEMO_USER_ID, limit=None)
        # Преобразуем записи БД в формат сообщений frontend
        return [
            {
                "id": str(message.message_id),
                "text": message.content,
                "role": message.role,
                "createdAt": message.created_at.isoformat(),
            }
            for message in messages
        ]


async def reply_to_message(content: str) -> str:
    # Убираем пробелы по краям и отклоняем пустое сообщение
    content = content.strip()
    if not content:
        raise ValueError("Message cannot be empty")

    # Формируем тестовый ответ; позже здесь будет вызов AI
    reply = f"Я получил твоё сообщение: {content}"
    # При успехе фиксируем обе записи, при ошибке откатываем транзакцию
    async with session_factory.begin() as session:
        if await get_user_by_id(session, user_id=DEMO_USER_ID) is None:
            raise ChatUserNotFoundError("Demo user not found")
        # Записываем сообщение пользователя
        await create_message(
            session, user_id=DEMO_USER_ID, content=content, role="user",
        )
        # Записываем ответ ассистента
        await create_message(
            session, user_id=DEMO_USER_ID, content=reply, role="assistant",
        )
    return reply
