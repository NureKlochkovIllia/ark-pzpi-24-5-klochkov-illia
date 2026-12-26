from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import InvalidDataError
from app.models.metric import MetricCode
from app.models.threshold import Direction, Threshold
from app.repositories.metric import MetricRepository
from app.repositories.room import RoomRepository
from app.repositories.threshold import ThresholdRepository
from app.schemas.threshold import ThresholdsReplace

# Навчальні початкові значення: (показник, напрям, межа, гістерезис).
DEFAULT_THRESHOLDS = (
    (MetricCode.CO2, Direction.ABOVE, 1000, 100),
    (MetricCode.PM25, Direction.ABOVE, 15, 3),
    (MetricCode.TEMPERATURE, Direction.ABOVE, 26, 0.5),
    (MetricCode.TEMPERATURE, Direction.BELOW, 18, 0.5),
    (MetricCode.HUMIDITY, Direction.ABOVE, 60, 3),
    (MetricCode.HUMIDITY, Direction.BELOW, 30, 3),
)


def build_default_thresholds(room_id: int) -> list[Threshold]:
    return [
        Threshold(
            room_id=room_id,
            metric_code=metric_code,
            direction=direction,
            limit_value=limit_value,
            hysteresis=hysteresis,
        )
        for metric_code, direction, limit_value, hysteresis in DEFAULT_THRESHOLDS
    ]


class ThresholdService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.rooms = RoomRepository(session)
        self.metrics = MetricRepository(session)
        self.thresholds = ThresholdRepository(session)

    async def list_for_room(self, room_id: int) -> list[Threshold]:
        await self.rooms.require(room_id)
        return await self.thresholds.list_for_room(room_id)

    async def replace(self, room_id: int, data: ThresholdsReplace) -> list[Threshold]:
        await self.rooms.require(room_id)
        await self._check_limits(data)
        await self.thresholds.delete_for_room(room_id)
        await self.thresholds.add_all(
            [Threshold(room_id=room_id, **item.model_dump()) for item in data.items]
        )
        await self.session.commit()
        return await self.thresholds.list_for_room(room_id)

    async def _check_limits(self, data: ThresholdsReplace) -> None:
        """Межа поза діапазоном датчика ніколи не спрацювала б."""
        metrics = await self.metrics.map_by_code()
        for item in data.items:
            if not metrics[item.metric_code].is_in_range(item.limit_value):
                raise InvalidDataError(
                    "limit_out_of_range", f"Межа {item.metric_code} поза діапазоном показника"
                )
