"""Standalone FastAPI time-off service."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy import text

from .database import create_database_engine
from .handlers.requests import router as requests_router
from .models import Base
from .seed_users import read_users, seed_users


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = create_database_engine()
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        # MVP only: create missing tables directly, no Alembic/migrations.
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            
            # create_all does not alter existing tables; add the relationship safely.
            await connection.execute(text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS buddy_id BIGINT "
                "REFERENCES users(user_id) ON DELETE SET NULL"
            ))

        # Self-contained snapshot of AI Buddy's seed; never connects to its DB.
        async with app.state.session_factory.begin() as session:
            await seed_users(session, read_users())
        yield
    finally:
        await engine.dispose()


app = FastAPI(title="Time Off Service API", lifespan=lifespan)


@app.get("/")
async def health_check():
    return {"status": "Time Off Service is running"}


app.include_router(requests_router)
