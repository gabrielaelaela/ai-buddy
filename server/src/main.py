
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.handlers.http import router as http_router
from src.handlers.websocket import router as websocket_router


app = FastAPI(title="AI Buddy API")


# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Проверка работоспособности сервера
@app.get("/")
async def health_check():
    return {
        "status": "Server is running"
    }


# Подключаем HTTP-маршруты чата
app.include_router(http_router)

# Подключаем WebSocket-маршрут
app.include_router(websocket_router)
