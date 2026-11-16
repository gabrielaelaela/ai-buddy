import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from src.database import get_session
from src.main import app
from src.models import Base
from src.seed_users import read_users, seed_users


class AsyncSessionAdapter:
    """Wrap sync SQLite for async API tests without an external DB driver."""

    def __init__(self, session: Session):
        self.sync = session

    async def get(self, *args, **kwargs):
        return self.sync.get(*args, **kwargs)

    async def scalar(self, *args, **kwargs):
        return self.sync.scalar(*args, **kwargs)
    
    async def execute(self, *args, **kwargs):
        return self.sync.execute(*args, **kwargs)

    async def scalars(self, *args, **kwargs):
        return self.sync.scalars(*args, **kwargs)

    async def flush(self):
        return self.sync.flush()

    def add(self, value):
        self.sync.add(value)

    async def commit(self):
        return self.sync.commit()

    async def rollback(self):
        return self.sync.rollback()

    async def refresh(self, value):
        return self.sync.refresh(value)


@pytest.fixture
async def client():
    engine = create_engine("sqlite:///:memory:", poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)

    with Session(engine) as session:
        await seed_users(AsyncSessionAdapter(session), read_users())
        session.commit()

    async def get_test_session():
        with Session(engine, expire_on_commit=False) as session:
            yield AsyncSessionAdapter(session)

    app.dependency_overrides[get_session] = get_test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
            yield http
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
