
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.database import engine
from src.seed_data import seed_demo_data

from src.handlers.websocket import router as websocket_router
from src.handlers.checklists import router as checklists_router
from src.handlers.users import router as users_router
from src.handlers.curator import router as curator_router

import logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        # Загружаем пользователей, чек-листы и назначения из JSON
        await seed_demo_data()

        # Индексируем базу знаний
        try:
            from src.agent.rag import reindex

            count = await reindex()
            logger.info(
                "База знаний успешно проиндексирована: %s фрагментов",
                count
            )

        except Exception:
            logger.exception(
                "Не удалось проиндексировать базу знаний"
            )

        yield

    finally:
        await engine.dispose()


app = FastAPI(title="AI Buddy API", lifespan=lifespan)


# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
    ],
    allow_origin_regex=r"http://(192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+):(8080|8081)",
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

# Подключаем WebSocket-маршрут
app.include_router(websocket_router)

# Загружаем чек-листы и сохраняем прогресс через HTTP
app.include_router(checklists_router)

# Загружаем пользователей через HTTP
app.include_router(users_router)
app.include_router(curator_router)