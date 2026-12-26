import uuid

from sqlalchemy import select

from app.core.errors import NotFoundError
from app.models.room import Room
from app.models.user import Locale
from app.repositories.base import ICU_COLLATIONS, BaseRepository
from app.schemas.common import PageParams


class RoomRepository(BaseRepository[Room]):
    model = Room

    async def require(self, room_id: int) -> Room:
        return self.found(await self.get(room_id))

    @staticmethod
    def found(room: Room | None) -> Room:
        """Спільна для всіх сервісів реакція на відсутнє приміщення."""
        if room is None:
            raise NotFoundError("room_not_found", "Приміщення не знайдено")
        return room

    async def find_by_qr_token(self, token: uuid.UUID) -> Room | None:
        return await self.session.scalar(select(Room).where(Room.qr_token == token))

    async def list_sorted(self, page: PageParams, locale: Locale) -> tuple[list[Room], int]:
        name = Room.name.collate(ICU_COLLATIONS[locale])
        return await self.paginate(select(Room).order_by(name, Room.id), page)
