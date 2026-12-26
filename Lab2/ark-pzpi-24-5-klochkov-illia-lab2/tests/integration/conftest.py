"""Схема створюється міграціями один раз, дані очищуються після кожного тесту."""

import asyncio
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.core.database import get_engine, get_session_factory
from app.core.deps import get_now
from app.core.security import create_access_token, hash_node_key, hash_password
from app.main import app
from app.models import Node, Role, Room, User

PASSWORD = "test-password-1"
NODE_KEY = "test-node-key"
NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
DATA_TABLES = "users, rooms, nodes, thresholds, measurements, journal_entries"


async def recreate_database() -> None:
    settings = get_settings()
    admin = create_async_engine(settings.database_url("postgres"), isolation_level="AUTOCOMMIT")
    async with admin.connect() as connection:
        await connection.execute(text(f'DROP DATABASE IF EXISTS "{settings.db_name}" (FORCE)'))
        await connection.execute(text(f'CREATE DATABASE "{settings.db_name}"'))
    await admin.dispose()


@pytest.fixture(scope="session")
def migrated_database() -> None:
    """Синхронна фікстура: env.py Alembic сам запускає цикл подій."""
    asyncio.run(recreate_database())
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(scope="session")
async def engine(migrated_database) -> AsyncIterator:
    yield get_engine()
    await get_engine().dispose()


@pytest.fixture(autouse=True)
async def clean_data(engine) -> AsyncIterator[None]:
    yield
    async with engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {DATA_TABLES} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def frozen_time() -> Iterator[None]:
    """Фіксований час робить перевірки застарілості та майбутнього відтворюваними."""
    app.dependency_overrides[get_now] = lambda: NOW
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def set_time():
    def move(moment: datetime) -> None:
        app.dependency_overrides[get_now] = lambda: moment

    return move


@pytest.fixture
async def session(engine) -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as db:
        yield db


@pytest.fixture
async def client(engine) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test/api/v1") as http:
        yield http


@pytest.fixture
def make_user(session):
    async def make(role: Role = Role.VIEWER, email: str | None = None, **fields) -> User:
        user = User(
            email=email or f"{role.value}@example.com",
            full_name=fields.pop("full_name", role.value.title()),
            password_hash=hash_password(PASSWORD),
            role=role,
            **fields,
        )
        session.add(user)
        await session.commit()
        return user

    return make


def auth_headers(user: User) -> dict[str, str]:
    # Справжній час: PyJWT перевіряє строк дії за системним годинником.
    token = create_access_token(user.id, datetime.now(UTC) - timedelta(seconds=1))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def admin(make_user) -> dict[str, str]:
    return auth_headers(await make_user(Role.ADMIN))


@pytest.fixture
async def operator(make_user) -> dict[str, str]:
    return auth_headers(await make_user(Role.OPERATOR))


@pytest.fixture
async def viewer(make_user) -> dict[str, str]:
    return auth_headers(await make_user(Role.VIEWER))


@pytest.fixture
async def room(session) -> Room:
    entity = Room(name="Аудиторія 101", floor=1)
    session.add(entity)
    await session.commit()
    return entity


@pytest.fixture
async def node(session, room) -> Node:
    entity = Node(
        room_id=room.id, serial="AQ-1", name="Вузол 1", api_key_hash=hash_node_key(NODE_KEY)
    )
    session.add(entity)
    await session.commit()
    return entity


@pytest.fixture
def node_headers(node) -> dict[str, str]:
    return {"X-Node-Key": NODE_KEY}


def record(at: datetime = NOW, **values) -> dict:
    channels = values or {"co2_ppm": 800, "pm25_ugm3": 5, "temp_c": 22, "humidity": 45}
    return {"at": at.isoformat().replace("+00:00", "Z"), **channels}


@pytest.fixture
def send(client, node_headers):
    """Надсилає пакет від тестового вузла."""

    async def post(*records, **body):
        payload = {"records": list(records), **body}
        return await client.post("/ingest/measurements", json=payload, headers=node_headers)

    return post
