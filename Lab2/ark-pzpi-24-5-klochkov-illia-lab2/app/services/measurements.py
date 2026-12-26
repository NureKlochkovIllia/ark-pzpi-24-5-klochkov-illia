from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import InvalidDataError
from app.models.measurement import Measurement
from app.models.metric import Metric, MetricCode
from app.repositories.measurement import MeasurementRepository
from app.repositories.metric import MetricRepository
from app.repositories.room import RoomRepository
from app.schemas.common import PageParams
from app.schemas.measurement import LatestRead, LatestValue

STALE_AFTER = timedelta(seconds=90)


def _is_stale(
    measurement: Measurement | None, last_seen_at: datetime | None, now: datetime
) -> bool:
    """Зв'язку з вузлом замало: окремий датчик міг замовкнути, а вузол міг змінити приміщення."""
    if measurement is None or last_seen_at is None:
        return True
    return now - min(measurement.measured_at, last_seen_at) > STALE_AFTER


class MeasurementService:
    def __init__(self, session: AsyncSession) -> None:
        self.rooms = RoomRepository(session)
        self.metrics = MetricRepository(session)
        self.measurements = MeasurementRepository(session)

    async def list_metrics(self) -> list[Metric]:
        return await self.metrics.list_all()

    async def history(
        self,
        room_id: int,
        page: PageParams,
        metric: MetricCode | None,
        since: datetime | None,
        until: datetime | None,
    ) -> tuple[list[Measurement], int]:
        if since is not None and until is not None and since > until:
            raise InvalidDataError("invalid_period", "Початок періоду пізніше за кінець")
        await self.rooms.require(room_id)
        return await self.measurements.list_for_room(room_id, page, metric, since, until)

    async def latest(self, room_id: int, now: datetime) -> LatestRead:
        await self.rooms.require(room_id)
        rows = await self.measurements.latest_per_metric(room_id)
        return LatestRead(room_id=room_id, items=[self._to_latest(*row, now=now) for row in rows])

    def _to_latest(
        self,
        metric: Metric,
        measurement: Measurement | None,
        last_seen_at: datetime | None,
        *,
        now: datetime,
    ) -> LatestValue:
        return LatestValue(
            metric_code=metric.code,
            unit=metric.unit,
            value=measurement.value if measurement else None,
            measured_at=measurement.measured_at if measurement else None,
            status=measurement.status if measurement else None,
            is_stale=_is_stale(measurement, last_seen_at, now),
        )
