
from fastapi import APIRouter, WebSocket, WebSocketDisconnect


router = APIRouter()


@router.websocket("/ws")
async def websocket_chat(websocket: WebSocket):
    await websocket.accept()

    try:
        while True:
            # Получаем сообщение от frontend
            request = await websocket.receive_json()

            # Проверяем тип сообщения
            if request.get("type") != "message":
                await websocket.send_json({
                    "type": "error",
                    "error": "Unknown message type"
                })
                continue

            # Получаем и очищаем текст
            text = request.get("text", "").strip()

            if not text:
                await websocket.send_json({
                    "type": "error",
                    "error": "Message cannot be empty"
                })
                continue

            # Временно возвращаем тестовый ответ
            reply = f"Я получил твоё сообщение: {text}"

            # Отправляем ответ frontend
            await websocket.send_json({
                "type": "message",
                "text": reply
            })

    except WebSocketDisconnect:
        print("WebSocket client disconnected")
