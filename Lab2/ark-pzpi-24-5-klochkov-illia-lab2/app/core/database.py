"""Підключення до бази даних."""

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings


@lru_cache
def get_engine() -> AsyncEngine:
    """Один пул з'єднань на процес; створюється лише за першого звернення."""
    return create_async_engine(get_settings().database_url(), pool_pre_ping=True)


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    # expire_on_commit=False: відповідь формується після commit без повторних запитів.
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    """Сесія на один запит. Незафіксовані зміни відкочуються під час закриття."""
    async with get_session_factory()() as session:
        yield session
