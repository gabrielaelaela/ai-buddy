
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, call

import pytest

import src.services.chat as service


class FakeAsyncContextManager:
    """Имитирует асинхронный контекстный менеджер сессии."""

    def __init__(self, session):
        self.session = session

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class FakeSessionFactory:
    """Имитирует обычную сессию и транзакционную сессию."""

    def __init__(self, sessions=None, transaction_sessions=None):
        self.sessions = list(sessions or [])
        self.transaction_sessions = list(transaction_sessions or [])

    def __call__(self):
        return FakeAsyncContextManager(self.sessions.pop(0))

    def begin(self):
        return FakeAsyncContextManager(self.transaction_sessions.pop(0))


def make_user(
    user_id=1,
    name="Иван Иванов",
    position="Разработчик",
    team="Backend",
    buddy_id=None,
    lead_id=None,
):
    return SimpleNamespace(
        user_id=user_id,
        name=name,
        position=position,
        team=team,
        buddy_id=buddy_id,
        lead_id=lead_id,
    )


def make_message(
    message_id=1,
    content="Привет!",
    role="assistant",
    sources=None,
):
    return SimpleNamespace(
        message_id=message_id,
        content=content,
        role=role,
        sources=sources or [],
        created_at=datetime(2026, 1, 10, tzinfo=timezone.utc),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("buddy_id", "lead_id", "is_curator", "expected_role"),
    [
        (None, None, False, None),
        (10, 3, False, "Стажёр"),
        (None, 3, True, "Куратор"),  # Иван: lead_id не превращает куратора в стажёра.
        (10, None, True, "Стажёр / Куратор"),
    ],
)
async def test_get_chat_user_returns_user_role(
    monkeypatch, buddy_id, lead_id, is_curator, expected_role
):
    """Роль в WebSocket совпадает с ролью в форме авторизации."""
    user = make_user(buddy_id=buddy_id, lead_id=lead_id)

    session = MagicMock()
    session.scalar = AsyncMock()
    session.scalar = AsyncMock(return_value=2 if is_curator else None)

    factory = FakeSessionFactory(sessions=[session])
    monkeypatch.setattr(service, "session_factory", factory)
    monkeypatch.setattr(
        service,
        "get_user_by_id",
        AsyncMock(return_value=user),
    )

    result = await service.get_chat_user(user_id=1)

    assert result == {
        "user_id": "1",
        "name": "Иван Иванов",
        "position": "Разработчик",
        "role": expected_role,
    }



@pytest.mark.asyncio
async def test_get_chat_user_raises_when_user_not_found(monkeypatch):
    """Выбрасывает ошибку, если пользователь не найден."""
    session = MagicMock()

    factory = FakeSessionFactory(sessions=[session])
    monkeypatch.setattr(service, "session_factory", factory)
    monkeypatch.setattr(
        service,
        "get_user_by_id",
        AsyncMock(return_value=None),
    )

    with pytest.raises(service.ChatUserNotFoundError, match="User not found"):
        await service.get_chat_user(user_id=999)

    # Если пользователь не найден, дополнительный SQL-запрос не выполняется.
    assert session.scalar.call_count == 0



@pytest.mark.asyncio
async def test_get_chat_history_returns_existing_messages(monkeypatch):
    """Возвращает существующую историю без создания приветствия."""
    user = make_user()
    messages = [
        make_message(1, "Привет", "user"),
        make_message(2, "Здравствуйте!", "assistant"),
    ]

    session = MagicMock()
    session.scalar = AsyncMock(return_value=user)

    factory = FakeSessionFactory(transaction_sessions=[session])
    monkeypatch.setattr(service, "session_factory", factory)

    get_messages = AsyncMock(return_value=messages)
    create = AsyncMock()

    monkeypatch.setattr(service, "get_user_messages", get_messages)
    monkeypatch.setattr(service, "create_message", create)

    result = await service.get_chat_history(user_id=1)

    assert len(result) == 2
    assert result[0]["id"] == "1"
    assert result[0]["text"] == "Привет"
    assert result[0]["role"] == "user"
    assert result[1]["text"] == "Здравствуйте!"
    assert result[1]["role"] == "assistant"
    assert result[0]["createdAt"] == messages[0].created_at.isoformat()

    get_messages.assert_awaited_once_with(
        session,
        user_id=1,
        limit=None,
    )
    create.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_chat_history_creates_welcome_message(monkeypatch):
    """Создаёт приветствие, если история пользователя пуста."""
    user = make_user(
        name="Иван Иванов",
        team="Backend",
        buddy_id=None,
        lead_id=None,
    )

    session = MagicMock()
    session.scalar = AsyncMock(return_value=user)

    factory = FakeSessionFactory(transaction_sessions=[session])
    monkeypatch.setattr(service, "session_factory", factory)

    monkeypatch.setattr(
        service,
        "get_user_messages",
        AsyncMock(return_value=[]),
    )

    welcome = make_message(
        message_id=10,
        content="Привет, Иван! Добро пожаловать в команду!",
    )
    create = AsyncMock(return_value=welcome)
    monkeypatch.setattr(service, "create_message", create)

    monkeypatch.setattr(
        service,
        "get_user_by_id",
        AsyncMock(),
    )

    result = await service.get_chat_history(user_id=1)

    assert len(result) == 1
    assert result[0]["id"] == "10"
    assert result[0]["role"] == "assistant"

    call_kwargs = create.await_args.kwargs
    assert call_kwargs["user_id"] == 1
    assert call_kwargs["role"] == "assistant"
    assert "Привет, Иван!" in call_kwargs["content"]
    assert "Backend" in call_kwargs["content"]
    assert "Разработчик" in call_kwargs["content"]


@pytest.mark.asyncio
async def test_get_chat_history_includes_buddy_and_lead(monkeypatch):
    """Добавляет имена бадди и руководителя в приветствие."""
    user = make_user(buddy_id=2, lead_id=3)
    buddy = make_user(user_id=2, name="Пётр Бадди")
    lead = make_user(user_id=3, name="Анна Руководитель")

    session = MagicMock()
    session.scalar = AsyncMock(return_value=user)

    factory = FakeSessionFactory(transaction_sessions=[session])
    monkeypatch.setattr(service, "session_factory", factory)

    monkeypatch.setattr(
        service,
        "get_user_messages",
        AsyncMock(return_value=[]),
    )

    get_user = AsyncMock(side_effect=[buddy, lead])
    monkeypatch.setattr(service, "get_user_by_id", get_user)

    welcome = make_message()
    create = AsyncMock(return_value=welcome)
    monkeypatch.setattr(service, "create_message", create)

    await service.get_chat_history(user_id=1)

    assert get_user.await_count == 2
    assert get_user.await_args_list == [
        call(session, user_id=2),
        call(session, user_id=3),
    ]

    content = create.await_args.kwargs["content"]
    assert "Пётр Бадди" in content
    assert "Анна Руководитель" in content


@pytest.mark.asyncio
async def test_get_chat_history_raises_when_user_not_found(monkeypatch):
    """Не загружает историю, если пользователь не найден."""
    session = MagicMock()
    session.scalar = AsyncMock(return_value=None)

    factory = FakeSessionFactory(transaction_sessions=[session])
    monkeypatch.setattr(service, "session_factory", factory)

    get_messages = AsyncMock()
    monkeypatch.setattr(service, "get_user_messages", get_messages)

    with pytest.raises(service.ChatUserNotFoundError, match="User not found"):
        await service.get_chat_history(user_id=999)

    get_messages.assert_not_awaited()


@pytest.mark.asyncio
async def test_reply_to_message_returns_and_saves_answer(monkeypatch):
    """Получает ответ AI, сохраняет оба сообщения и возвращает источники."""
    user = make_user()
    history_messages = [
        make_message(1, "Предыдущий вопрос", "user"),
        make_message(2, "Предыдущий ответ", "assistant"),
    ]

    read_session = MagicMock()
    read_session.scalar = AsyncMock(return_value=user)

    write_session = MagicMock()
    write_session.scalar = AsyncMock(return_value=user)

    factory = FakeSessionFactory(
        sessions=[read_session],
        transaction_sessions=[write_session],
    )
    monkeypatch.setattr(service, "session_factory", factory)

    get_messages = AsyncMock(return_value=history_messages)
    monkeypatch.setattr(service, "get_user_messages", get_messages)

    sources = [
        {"title": "Документация", "url": "https://example.com"}
    ]
    answer = AsyncMock(
        return_value={
            "answer": "Ответ AI",
            "sources": sources,
        }
    )
    monkeypatch.setattr(service, "answer", answer)

    create = AsyncMock()
    monkeypatch.setattr(service, "create_message", create)

    result = await service.reply_to_message(
        content="  Новый вопрос  ",
        user_id=1,
    )

    assert result == {
        "answer": "Ответ AI",
        "sources": sources,
    }

    answer.assert_awaited_once_with(
        question="Новый вопрос",
        history=[
            {
                "role": "user",
                "content": "Предыдущий вопрос",
                "sources": [],
            },
            {
                "role": "assistant",
                "content": "Предыдущий ответ",
                "sources": [],
            },
        ],
        user_id=1,
    )

    assert create.await_count == 2

    assert create.await_args_list[0].kwargs == {
        "user_id": 1,
        "content": "Новый вопрос",
        "role": "user",
    }

    assert create.await_args_list[1].kwargs == {
        "user_id": 1,
        "content": "Ответ AI",
        "role": "assistant",
        "sources": sources,
    }


@pytest.mark.asyncio
async def test_reply_to_message_rejects_empty_content(monkeypatch):
    """Отклоняет пустое сообщение до обращения к базе."""
    factory = FakeSessionFactory()
    monkeypatch.setattr(service, "session_factory", factory)

    answer = AsyncMock()
    monkeypatch.setattr(service, "answer", answer)

    with pytest.raises(ValueError, match="Message cannot be empty"):
        await service.reply_to_message(
            content="   ",
            user_id=1,
        )

    answer.assert_not_awaited()


@pytest.mark.asyncio
async def test_reply_to_message_raises_when_user_not_found(monkeypatch):
    """Не вызывает AI, если пользователь не найден."""
    session = MagicMock()
    session.scalar = AsyncMock(return_value=None)

    factory = FakeSessionFactory(sessions=[session])
    monkeypatch.setattr(service, "session_factory", factory)

    answer = AsyncMock()
    monkeypatch.setattr(service, "answer", answer)

    with pytest.raises(service.ChatUserNotFoundError, match="User not found"):
        await service.reply_to_message(
            content="Вопрос",
            user_id=999,
        )

    answer.assert_not_awaited()
