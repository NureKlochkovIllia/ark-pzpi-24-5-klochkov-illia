import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.room import Room
from app.models.user import User
from app.repositories.room import RoomRepository
from app.repositories.threshold import ThresholdRepository
from app.schemas.common import PageParams
from app.schemas.room import RoomCreate, RoomUpdate
from app.services.integrity import translate_conflicts
from app.services.thresholds import build_default_thresholds


class RoomService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.rooms = RoomRepository(session)
        self.thresholds = ThresholdRepository(session)

    async def list_rooms(self, page: PageParams, viewer: User) -> tuple[list[Room], int]:
        return await self.rooms.list_sorted(page, viewer.locale)

    async def get(self, room_id: int) -> Room:
        return await self.rooms.require(room_id)

    async def get_by_qr_token(self, token: uuid.UUID) -> Room:
        return self.rooms.found(await self.rooms.find_by_qr_token(token))

    async def create(self, data: RoomCreate) -> Room:
        """Приміщення одразу отримує пороги в тій самій транзакції."""
        with translate_conflicts():
            room = await self.rooms.add(Room(**data.model_dump()))
        await self.thresholds.add_all(build_default_thresholds(room.id))
        await self.session.commit()
        return room

    async def update(self, room_id: int, data: RoomUpdate) -> Room:
        room = await self.get(room_id)
        for field, value in data.changes().items():
            setattr(room, field, value)
        with translate_conflicts():
            await self.rooms.flush()
        await self.session.commit()
        return room

    async def delete(self, room_id: int) -> None:
        room = await self.get(room_id)
        with translate_conflicts():
            await self.rooms.delete(room)
        await self.session.commit()
