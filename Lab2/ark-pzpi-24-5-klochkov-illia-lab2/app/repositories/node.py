from sqlalchemy import select

from app.models.node import Node
from app.models.user import Locale
from app.repositories.base import ICU_COLLATIONS, BaseRepository
from app.schemas.common import PageParams


class NodeRepository(BaseRepository[Node]):
    model = Node

    async def find_by_key_hash(self, key_hash: str) -> Node | None:
        return await self.session.scalar(select(Node).where(Node.api_key_hash == key_hash))

    async def find_by_serial(self, serial: str) -> Node | None:
        return await self.session.scalar(select(Node).where(Node.serial == serial))

    async def list_sorted(self, page: PageParams, locale: Locale) -> tuple[list[Node], int]:
        name = Node.name.collate(ICU_COLLATIONS[locale])
        return await self.paginate(select(Node).order_by(name, Node.id), page)
