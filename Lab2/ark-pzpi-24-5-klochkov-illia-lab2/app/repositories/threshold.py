from sqlalchemy import delete, select

from app.models.threshold import Threshold
from app.repositories.base import BaseRepository


class ThresholdRepository(BaseRepository[Threshold]):
    model = Threshold

    async def list_for_room(self, room_id: int) -> list[Threshold]:
        statement = (
            select(Threshold)
            .where(Threshold.room_id == room_id)
            .order_by(Threshold.metric_code, Threshold.direction)
        )
        return list(await self.session.scalars(statement))

    async def add_all(self, thresholds: list[Threshold]) -> None:
        self.session.add_all(thresholds)
        await self.session.flush()

    async def delete_for_room(self, room_id: int) -> None:
        await self.session.execute(delete(Threshold).where(Threshold.room_id == room_id))
