
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.database import engine
from src.seed_users import seed_demo_users

from src.handlers.http import router as http_router
from src.handlers.websocket import router as websocket_router
from src.handlers.checklists import router as checklists_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        # Загружаем тестовые профили перед приёмом запросов
        await seed_demo_users()
        yield
    finally:
        # Освобождаем соединения с БД при остановке приложения
        await engine.dispose()


app = FastAPI(title="AI Buddy API", lifespan=lifespan)


# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
    allow_origin_regex=r"http://(192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+):8080",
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

# Загружаем чек-листы и сохраняем прогресс через HTTP
app.include_router(checklists_router)
