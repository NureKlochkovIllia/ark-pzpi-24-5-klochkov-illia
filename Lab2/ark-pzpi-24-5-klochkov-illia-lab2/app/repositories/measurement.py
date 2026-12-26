from datetime import datetime

from sqlalchemy import Row, select, true
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from app.models.measurement import Measurement
from app.models.metric import Metric
from app.models.node import Node
from app.repositories.base import BaseRepository
from app.schemas.common import PageParams


class MeasurementRepository(BaseRepository[Measurement]):
    model = Measurement

    async def insert_new(self, rows: list[dict]) -> set[tuple[str, datetime]]:
        """Вставляє пакет одним запитом і повертає ключі лише справді нових рядків."""
        if not rows:
            return set()
        statement = (
            insert(Measurement)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["node_id", "metric_code", "measured_at"])
            .returning(Measurement.metric_code, Measurement.measured_at)
        )
        result = await self.session.execute(statement)
        return {(row.metric_code, row.measured_at) for row in result}

    async def list_for_room(
        self,
        room_id: int,
        page: PageParams,
        metric_code: str | None,
        since: datetime | None,
        until: datetime | None,
    ) -> tuple[list[Measurement], int]:
        statement = select(Measurement).where(Measurement.room_id == room_id)
        if metric_code is not None:
            statement = statement.where(Measurement.metric_code == metric_code)
        if since is not None:
            statement = statement.where(Measurement.measured_at >= since)
        if until is not None:
            statement = statement.where(Measurement.measured_at <= until)
        return await self.paginate(
            statement.order_by(Measurement.measured_at, Measurement.id), page
        )

    async def latest_per_metric(self, room_id: int) -> list[Row]:
        """Для кожного показника бере один найсвіжіший рядок за індексом, без перебору історії.

        Повертає трійки (Metric, Measurement | None, last_seen_at вузла | None).
        """
        newest = (
            select(Measurement)
            .where(Measurement.room_id == room_id, Measurement.metric_code == Metric.code)
            .order_by(Measurement.measured_at.desc(), Measurement.id.desc())
            .limit(1)
            .lateral()
        )
        latest = aliased(Measurement, newest)
        statement = (
            select(Metric, latest, Node.last_seen_at)
            .select_from(Metric)
            .outerjoin(latest, true())
            .outerjoin(Node, Node.id == latest.node_id)
            .order_by(Metric.code)
        )
        return list(await self.session.execute(statement))
