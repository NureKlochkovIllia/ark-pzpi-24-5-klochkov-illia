"""Демонстраційні дані. Повторний запуск додає лише те, чого бракує.

Запуск: python -m scripts.seed
"""

import asyncio
import math
from datetime import UTC, datetime, timedelta
from itertools import batched

from pydantic import Field
from pydantic_settings import BaseSettings
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_engine, get_session_factory
from app.core.security import hash_node_key, hash_password
from app.models import (
    JournalEntry,
    JournalKind,
    Locale,
    MeasurementStatus,
    MetricCode,
    Node,
    Role,
    Room,
    User,
)
from app.repositories.journal import JournalRepository
from app.repositories.measurement import MeasurementRepository
from app.repositories.node import NodeRepository
from app.repositories.room import RoomRepository
from app.repositories.threshold import ThresholdRepository
from app.repositories.user import UserRepository
from app.schemas.common import PageParams
from app.services.thresholds import build_default_thresholds

SAMPLE_PERIOD = timedelta(seconds=30)
HISTORY = timedelta(days=1)
INSERT_CHUNK = 1000
VENTILATION_EVERY = timedelta(hours=3)
VENTILATION_LENGTH = timedelta(minutes=15)

USERS = [
    (Role.ADMIN, "Олена Коваль"),
    (Role.OPERATOR, "Ігор Бондар"),
    (Role.VIEWER, "Марія Ткач"),
]
ROOMS = [
    ("Аудиторія 101", 1, 0.2, 0.3),
    ("Коворкінг", 2, 0.6, 0.4),
    ("Переговорна", 2, 0.8, 0.7),
]


class SeedSettings(BaseSettings):
    """Секрети демонстрації потрібні лише цьому сценарію, не застосунку."""

    seed_admin_password: str = Field(min_length=8)
    seed_operator_password: str = Field(min_length=8)
    seed_viewer_password: str = Field(min_length=8)
    seed_node_key_1: str = Field(min_length=8)
    seed_node_key_2: str = Field(min_length=8)
    seed_node_key_3: str = Field(min_length=8)

    def password_for(self, role: Role) -> str:
        return getattr(self, f"seed_{role}_password")

    def node_keys(self) -> list[str]:
        return [self.seed_node_key_1, self.seed_node_key_2, self.seed_node_key_3]


async def seed_users(session: AsyncSession, settings: SeedSettings) -> dict[Role, User]:
    repository = UserRepository(session)
    users = {}
    for role, full_name in USERS:
        email = f"{role}@airq.example.com"
        users[role] = await repository.find_by_email(email) or await repository.add(
            User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(settings.password_for(role)),
                role=role,
            )
        )
    return users


async def seed_rooms(session: AsyncSession) -> list[Room]:
    repository = RoomRepository(session)
    existing, _ = await repository.list_sorted(PageParams(limit=1000, offset=0), Locale.UK)
    by_name = {room.name: room for room in existing}
    rooms = []
    for name, floor, plan_x, plan_y in ROOMS:
        room = by_name.get(name)
        if room is None:
            room = await repository.add(Room(name=name, floor=floor, plan_x=plan_x, plan_y=plan_y))
            await ThresholdRepository(session).add_all(build_default_thresholds(room.id))
        rooms.append(room)
    return rooms


async def seed_nodes(session: AsyncSession, rooms: list[Room], keys: list[str]) -> list[Node]:
    repository = NodeRepository(session)
    nodes = []
    for number, (room, key) in enumerate(zip(rooms, keys, strict=True), start=1):
        serial = f"AQ-{number:04}"
        node = await repository.find_by_serial(serial) or await repository.add(
            Node(
                room_id=room.id,
                serial=serial,
                name=f"Вузол {number}",
                api_key_hash=hash_node_key(key),
                firmware_version="1.0.0",
            )
        )
        nodes.append(node)
    return nodes


def simulate_values(moment: datetime, shift: int) -> dict[MetricCode, float]:
    """Плавні добові коливання; CO₂ росте між провітрюваннями й спадає під час них."""
    cycle = VENTILATION_EVERY.total_seconds()
    since_ventilation = moment.timestamp() % cycle
    airing = VENTILATION_LENGTH.total_seconds()
    if since_ventilation < airing:
        co2 = 1300 - 800 * since_ventilation / airing
    else:
        co2 = 500 + 800 * (since_ventilation - airing) / (cycle - airing)
    wave = math.sin(moment.timestamp() / 3600 + shift)
    return {
        MetricCode.CO2: round(co2 + 30 * shift),
        MetricCode.PM25: round(9 + 5 * wave, 1),
        MetricCode.TEMPERATURE: round(22 + 2 * wave, 1),
        MetricCode.HUMIDITY: round(45 + 8 * wave),
    }


def build_measurements(node: Node, shift: int, now: datetime) -> list[dict]:
    # Вирівнювання за періодом не дає повторному запуску створити майже однакові рядки.
    period = SAMPLE_PERIOD.total_seconds()
    last = datetime.fromtimestamp(now.timestamp() // period * period, UTC)
    return [
        {
            "node_id": node.id,
            "room_id": node.room_id,
            "metric_code": metric_code,
            "measured_at": last - SAMPLE_PERIOD * step,
            "value": value,
            "status": MeasurementStatus.VALID,
        }
        for step in range(HISTORY // SAMPLE_PERIOD)
        for metric_code, value in simulate_values(last - SAMPLE_PERIOD * step, shift).items()
    ]


async def seed_measurements(session: AsyncSession, nodes: list[Node], now: datetime) -> int:
    repository = MeasurementRepository(session)
    added = 0
    for shift, node in enumerate(nodes):
        for chunk in batched(build_measurements(node, shift, now), INSERT_CHUNK, strict=False):
            added += len(await repository.insert_new(list(chunk)))
        node.last_seen_at = now
    return added


async def seed_journal(
    session: AsyncSession, rooms: list[Room], operator: User, now: datetime
) -> None:
    repository = JournalRepository(session)
    for room in rooms:
        _, total = await repository.list_for_room(room.id, PageParams(limit=1, offset=0))
        if total:
            continue
        started_at = now - timedelta(hours=2)
        await repository.add(
            JournalEntry(
                room_id=room.id,
                kind=JournalKind.VENTILATION,
                started_at=started_at,
                ended_at=started_at + VENTILATION_LENGTH,
                user_id=operator.id,
                note="Демонстраційний запис",
            )
        )


async def seed() -> None:
    settings = SeedSettings()
    now = datetime.now(UTC)
    async with get_session_factory()() as session, session.begin():
        users = await seed_users(session, settings)
        rooms = await seed_rooms(session)
        nodes = await seed_nodes(session, rooms, settings.node_keys())
        added = await seed_measurements(session, nodes, now)
        await seed_journal(session, rooms, users[Role.OPERATOR], now)
    await get_engine().dispose()
    print(f"Готово: користувачів {len(users)}, приміщень {len(rooms)}, нових вимірювань {added}")


if __name__ == "__main__":
    asyncio.run(seed())
