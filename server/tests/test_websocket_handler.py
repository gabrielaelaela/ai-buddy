
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from src.handlers import websocket as websocket_module
from src.services.chat import ChatUserNotFoundError


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(websocket_module.router)

    return TestClient(app)


@pytest.fixture
def mock_chat(monkeypatch):
    async def mock_get_chat_user(user_id):
        return {"id": user_id, "name": "Test User"}

    async def mock_get_chat_history(user_id):
        return [
            {"role": "user", "text": "Hello"},
            {"role": "assistant", "text": "Hi!"},
        ]

    async def mock_reply_to_message(text, user_id):
        return {
            "answer": f"Reply to: {text}",
            "sources": [],
        }

    monkeypatch.setattr(
        websocket_module,
        "get_chat_user",
        mock_get_chat_user,
    )
    monkeypatch.setattr(
        websocket_module,
        "get_chat_history",
        mock_get_chat_history,
    )
    monkeypatch.setattr(
        websocket_module,
        "reply_to_message",
        mock_reply_to_message,
    )


def test_websocket_invalid_user_id(client):
    invalid_ids = ["abc", "0", "-1"]

    for user_id in invalid_ids:
        with client.websocket_connect(
            f"/ws?user_id={user_id}"
        ) as websocket:
            response = websocket.receive_json()

            assert response == {
                "type": "error",
                "error": "Invalid user ID",
            }


def test_websocket_missing_user_id(client):
    with client.websocket_connect("/ws") as websocket:
        response = websocket.receive_json()

        assert response["type"] == "error"
        assert response["error"] == "Invalid user ID"


def test_websocket_user_not_found(client, monkeypatch):
    async def mock_get_chat_user(user_id):
        raise ChatUserNotFoundError()

    monkeypatch.setattr(
        websocket_module,
        "get_chat_user",
        mock_get_chat_user,
    )

    with client.websocket_connect("/ws?user_id=1") as websocket:
        response = websocket.receive_json()

        assert response == {
            "type": "error",
            "error": "User not found",
        }


def test_websocket_database_error_loading_history(
    client,
    monkeypatch,
):
    async def mock_get_chat_user(user_id):
        return {"id": user_id, "name": "Test User"}

    async def mock_get_chat_history(user_id):
        raise SQLAlchemyError("Database error")

    monkeypatch.setattr(
        websocket_module,
        "get_chat_user",
        mock_get_chat_user,
    )
    monkeypatch.setattr(
        websocket_module,
        "get_chat_history",
        mock_get_chat_history,
    )

    with client.websocket_connect("/ws?user_id=1") as websocket:
        response = websocket.receive_json()

        assert response == {
            "type": "error",
            "error": "Could not load history",
        }


def test_websocket_history_sent(client, mock_chat):
    with client.websocket_connect("/ws?user_id=1") as websocket:
        response = websocket.receive_json()

        assert response["type"] == "history"
        assert response["user"]["id"] == 1
        assert len(response["messages"]) == 2


def test_websocket_invalid_message_format(client, mock_chat):
    with client.websocket_connect("/ws?user_id=1") as websocket:
        websocket.receive_json()

        websocket.send_json(["invalid"])

        response = websocket.receive_json()

        assert response == {
            "type": "error",
            "error": "Invalid message",
        }


def test_websocket_unknown_message_type(client, mock_chat):
    with client.websocket_connect("/ws?user_id=1") as websocket:
        websocket.receive_json()

        websocket.send_json({
            "type": "unknown",
            "text": "Hello",
        })

        response = websocket.receive_json()

        assert response == {
            "type": "error",
            "error": "Unknown message type",
        }


def test_websocket_message_must_be_text(client, mock_chat):
    with client.websocket_connect("/ws?user_id=1") as websocket:
        websocket.receive_json()

        websocket.send_json({
            "type": "message",
            "text": 123,
        })

        response = websocket.receive_json()

        assert response == {
            "type": "error",
            "error": "Message must be text",
        }


@pytest.mark.parametrize("message", ["", "   ", "\n\t"])
def test_websocket_empty_message(client, mock_chat, message):
    with client.websocket_connect("/ws?user_id=1") as websocket:
        websocket.receive_json()

        websocket.send_json({
            "type": "message",
            "text": message,
        })

        response = websocket.receive_json()

        assert response == {
            "type": "error",
            "error": "Message cannot be empty",
        }


def test_websocket_successful_message(client, mock_chat):
    with client.websocket_connect("/ws?user_id=1") as websocket:
        history = websocket.receive_json()

        assert history["type"] == "history"

        websocket.send_json({
            "type": "message",
            "text": "  Hello!  ",
        })

        response = websocket.receive_json()

        assert response == {
            "type": "message",
            "text": "Reply to: Hello!",
            "sources": [],
        }


def test_websocket_reply_user_not_found(client, mock_chat, monkeypatch):
    async def mock_reply(text, user_id):
        raise ChatUserNotFoundError()

    monkeypatch.setattr(
        websocket_module,
        "reply_to_message",
        mock_reply,
    )

    with client.websocket_connect("/ws?user_id=1") as websocket:
        websocket.receive_json()

        websocket.send_json({
            "type": "message",
            "text": "Hello",
        })

        response = websocket.receive_json()

        assert response == {
            "type": "error",
            "error": "User not found",
        }


def test_websocket_database_error_saving_message(
    client,
    mock_chat,
    monkeypatch,
):
    async def mock_reply(text, user_id):
        raise SQLAlchemyError("Database error")

    monkeypatch.setattr(
        websocket_module,
        "reply_to_message",
        mock_reply,
    )

    with client.websocket_connect("/ws?user_id=1") as websocket:
        websocket.receive_json()

        websocket.send_json({
            "type": "message",
            "text": "Hello",
        })

        response = websocket.receive_json()

        assert response == {
            "type": "error",
            "error": "Could not save messages",
        }
