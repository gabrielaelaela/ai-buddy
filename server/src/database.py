"""Async PostgreSQL connections and request-scoped sessions."""

import os

from sqlalchemy import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def database_url() -> URL:
    # Собираем адрес подключения из переменных окружения
    return URL.create(
        "postgresql+psycopg",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        database=os.environ["POSTGRES_DB"],
    )


# Создаём пул соединений с проверкой соединения перед использованием
engine = create_async_engine(database_url(), pool_pre_ping=True)
# Фабрика выдаёт отдельные сессии и сохраняет доступ к полям после commit
session_factory = async_sessionmaker(engine, expire_on_commit=False)
