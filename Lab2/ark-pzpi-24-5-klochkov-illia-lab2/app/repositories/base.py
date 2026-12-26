"""Спільні операції репозиторіїв. Транзакцію завершує сервіс, тут лише flush."""

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import Base
from app.models.user import Locale
from app.schemas.common import PageParams

ICU_COLLATIONS = {Locale.UK: "uk-x-icu", Locale.EN: "en-x-icu"}


class BaseRepository[ModelT: Base]:
    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, entity_id: int) -> ModelT | None:
        return await self.session.get(self.model, entity_id)

    async def add(self, entity: ModelT) -> ModelT:
        self.session.add(entity)
        await self.session.flush()
        return entity

    async def delete(self, entity: ModelT) -> None:
        await self.session.delete(entity)
        await self.session.flush()

    async def flush(self) -> None:
        await self.session.flush()

    async def paginate(self, statement: Select, page: PageParams) -> tuple[list[ModelT], int]:
        """Повертає сторінку результатів і загальну кількість без урахування сторінки."""
        counted = select(func.count()).select_from(statement.order_by(None).subquery())
        total = await self.session.scalar(counted)
        rows = await self.session.scalars(statement.limit(page.limit).offset(page.offset))
        return list(rows), total
