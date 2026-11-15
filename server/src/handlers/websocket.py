
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from openai import OpenAIError
from sqlalchemy.exc import SQLAlchemyError

from src.services.chat import (
    ChatUserNotFoundError,
    get_chat_history,
    get_chat_user,
    reply_to_message,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws")
async def websocket_chat(websocket: WebSocket):
    await websocket.accept()

    try:
        # Получаем ID выбранного пользователя
        raw_user_id = websocket.query_params.get("user_id")

        try:
            user_id = int(raw_user_id)
            if user_id <= 0:
                raise ValueError
        except (TypeError, ValueError):
            await websocket.send_json({
                "type": "error",
                "error": "Invalid user ID",
            })
            await websocket.close(code=1008)
            return

        # Загружаем профиль и историю выбранного пользователя
        try:
            user = await get_chat_user(user_id)
            history = await get_chat_history(user_id)

        except ChatUserNotFoundError:
            await websocket.send_json({
                "type": "error",
                "error": "User not found",
            })
            await websocket.close(code=1008)
            return

        except SQLAlchemyError:
            logger.exception("Failed to load chat history")
            await websocket.send_json({
                "type": "error",
                "error": "Could not load history",
            })
            await websocket.close(code=1011)
            return

        await websocket.send_json({
            "type": "history",
            "messages": history,
            "user": user,
        })

        while True:
            request = await websocket.receive_json()

            if not isinstance(request, dict):
                await websocket.send_json({
                    "type": "error",
                    "error": "Invalid message",
                })
                continue

            if request.get("type") != "message":
                await websocket.send_json({
                    "type": "error",
                    "error": "Unknown message type",
                })
                continue

            content = request.get("text", "")

            if not isinstance(content, str):
                await websocket.send_json({
                    "type": "error",
                    "error": "Message must be text",
                })
                continue

            text = content.strip()

            if not text:
                await websocket.send_json({
                    "type": "error",
                    "error": "Message cannot be empty",
                })
                continue

            try:
                result = await reply_to_message(text, user_id)

            except ChatUserNotFoundError:
                await websocket.send_json({
                    "type": "error",
                    "error": "User not found",
                })
                continue

            except SQLAlchemyError:
                logger.exception("Failed to save chat messages")
                await websocket.send_json({
                    "type": "error",
                    "error": "Could not save messages",
                })
                continue

            except OpenAIError:
                logger.exception("AI request failed while processing chat message")
                await websocket.send_json({
                    "type": "error",
                    "error": "Не удалось получить ответ AI. Попробуй ещё раз.",
                })
                continue

            await websocket.send_json({
                "type": "message",
                "text": result["answer"],
                "sources": result["sources"],
            })

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
