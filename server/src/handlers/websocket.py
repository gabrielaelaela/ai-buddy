
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.exc import SQLAlchemyError

from src.services.chat import ChatUserNotFoundError, get_chat_history, get_chat_user, reply_to_message

logger = logging.getLogger(__name__)


router = APIRouter()


@router.websocket("/ws")
async def websocket_chat(websocket: WebSocket):
    # Принимаем WebSocket-подключение от frontend
    await websocket.accept()

    try:
        # Загружаем историю из БД до обработки новых сообщений
        try:
            # Имя для интерфейса берём из профиля в PostgreSQL
            user = await get_chat_user()
            history = await get_chat_history()
        except ChatUserNotFoundError:
            await websocket.send_json({"type": "error", "error": "Demo user not found"})
            await websocket.close(code=1011)
            return
        except SQLAlchemyError:
            logger.exception("Failed to load chat history")
            await websocket.send_json({"type": "error", "error": "Could not load history"})
            await websocket.close(code=1011)
            return
        # Отправляем сохранённую переписку для отображения в чате
        await websocket.send_json({
            "type": "history",
            "messages": history,
            "user": user
        })

        while True:
            # Получаем сообщение от frontend
            request = await websocket.receive_json()
            if not isinstance(request, dict):
                await websocket.send_json({"type": "error", "error": "Invalid message"})
                continue

            # Проверяем тип сообщения
            if request.get("type") != "message":
                await websocket.send_json({
                    "type": "error",
                    "error": "Unknown message type"
                })
                continue

            # Получаем и очищаем текст
            content = request.get("text", "")
            if not isinstance(content, str):
                await websocket.send_json({"type": "error", "error": "Message must be text"})
                continue
            text = content.strip()

            if not text:
                await websocket.send_json({
                    "type": "error",
                    "error": "Message cannot be empty"
                })
                continue

            # Сохраняем сообщение и ответ одной транзакцией
            try:
                result = await reply_to_message(text)
            except ChatUserNotFoundError:
                await websocket.send_json({"type": "error", "error": "Demo user not found"})
                continue
            except SQLAlchemyError:
                logger.exception("Failed to save chat messages")
                await websocket.send_json({"type": "error", "error": "Could not save messages"})
                continue

            # Отправляем ответ и источники frontend
            await websocket.send_json({
                "type": "message",
                "text": result["answer"],
                "sources": result["sources"]
            })

    except WebSocketDisconnect:
        print("WebSocket client disconnected")
