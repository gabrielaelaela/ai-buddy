"""Message persistence and user history queries."""

from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Message


async def create_message(
    session: AsyncSession,
    *,
    user_id: int,
    content: str,
    role: Literal["user", "assistant"],
    sources: list[dict[str, str]] | None = None,
) -> Message:
    """Insert a message and load its generated ID/time without committing.

    The user must exist. Database errors propagate to the caller, which is
    responsible for rolling back the transaction.
    """
    # Проверяем роль отправителя и наличие текста перед записью в БД
    if role not in ("user", "assistant"):
        raise ValueError("role must be 'user' or 'assistant'")
    if not content.strip():
        raise ValueError("content must not be blank")

    # Создаём запись сообщения для указанного пользователя
    message = Message(
        user_id=user_id, content=content, role=role,
        sources=sources if sources is not None else [],
    )
    session.add(message)
    # Получаем ID и время из БД, не фиксируя транзакцию
    await session.flush()
    return message


async def get_user_messages(
    session: AsyncSession,
    *,
    user_id: int,
    limit: int | None = 100,
    offset: int = 0,
) -> list[Message]:
    """Return history oldest first, with message_id breaking timestamp ties.

    Pagination starts at the oldest message. No messages (including for an
    unknown user) returns an empty list.
    """
    # Проверяем параметры пагинации; None означает загрузку всей истории
    if limit is not None and limit <= 0:
        raise ValueError("limit must be positive")
    if offset < 0:
        raise ValueError("offset must not be negative")

    # Выбираем сообщения одного пользователя в стабильном порядке
    result = await session.scalars(
        select(Message)
        .where(Message.user_id == user_id)
        .order_by(Message.created_at, Message.message_id)
        .limit(limit)
        .offset(offset)
    )
    return list(result)
