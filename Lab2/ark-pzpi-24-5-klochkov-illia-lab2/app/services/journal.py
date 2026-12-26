from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import InvalidDataError, NotFoundError
from app.models.journal import JournalEntry
from app.models.user import User
from app.repositories.journal import JournalRepository
from app.repositories.room import RoomRepository
from app.schemas.common import PageParams
from app.schemas.journal import JournalEntryCreate, JournalEntryUpdate


class JournalService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.rooms = RoomRepository(session)
        self.journal = JournalRepository(session)

    async def list_for_room(self, room_id: int, page: PageParams) -> tuple[list[JournalEntry], int]:
        await self.rooms.require(room_id)
        return await self.journal.list_for_room(room_id, page)

    async def create(
        self, room_id: int, data: JournalEntryCreate, author: User, now: datetime
    ) -> JournalEntry:
        await self.rooms.require(room_id)
        fields = data.model_dump() | {"started_at": data.started_at or now}
        self._check_period(fields["started_at"], fields["ended_at"])
        entry = await self.journal.add(JournalEntry(**fields, room_id=room_id, user_id=author.id))
        await self.session.commit()
        return entry

    async def update(self, entry_id: int, data: JournalEntryUpdate) -> JournalEntry:
        entry = await self.journal.get(entry_id)
        if entry is None:
            raise NotFoundError("journal_entry_not_found", "Запис журналу не знайдено")
        changes = data.changes()
        self._check_period(
            changes.get("started_at", entry.started_at), changes.get("ended_at", entry.ended_at)
        )
        for field, value in changes.items():
            setattr(entry, field, value)
        await self.session.commit()
        return entry

    def _check_period(self, started_at: datetime, ended_at: datetime | None) -> None:
        if ended_at is not None and ended_at < started_at:
            raise InvalidDataError("invalid_period", "Кінець дії раніше за початок")
