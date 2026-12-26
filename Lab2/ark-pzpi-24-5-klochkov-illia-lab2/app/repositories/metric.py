from sqlalchemy import select

from app.models.metric import Metric
from app.repositories.base import BaseRepository


class MetricRepository(BaseRepository[Metric]):
    model = Metric

    async def list_all(self) -> list[Metric]:
        return list(await self.session.scalars(select(Metric).order_by(Metric.code)))

    async def map_by_code(self) -> dict[str, Metric]:
        return {metric.code: metric for metric in await self.list_all()}
