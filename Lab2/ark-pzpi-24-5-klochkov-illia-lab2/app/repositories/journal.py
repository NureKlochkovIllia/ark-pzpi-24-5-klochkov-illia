from datetime import datetime

from sqlalchemy import select

from app.models.journal import JournalEntry, JournalKind
from app.repositories.base import BaseRepository
from app.schemas.common import PageParams


class JournalRepository(BaseRepository[JournalEntry]):
    model = JournalEntry

    async def list_for_room(self, room_id: int, page: PageParams) -> tuple[list[JournalEntry], int]:
        statement = (
            select(JournalEntry)
            .where(JournalEntry.room_id == room_id)
            .order_by(JournalEntry.started_at.desc(), JournalEntry.id.desc())
        )
        return await self.paginate(statement, page)

    async def list_for_user(self, user_id: int) -> list[JournalEntry]:
        statement = (
            select(JournalEntry)
            .where(JournalEntry.user_id == user_id)
            .order_by(JournalEntry.started_at, JournalEntry.id)
        )
        return list(await self.session.scalars(statement))

    async def find_by_node_start(
        self, node_id: int, kind: JournalKind, started_at: datetime
    ) -> JournalEntry | None:
        statement = select(JournalEntry).where(
            JournalEntry.node_id == node_id,
            JournalEntry.kind == kind,
            JournalEntry.started_at == started_at,
        )
        return await self.session.scalar(statement)
