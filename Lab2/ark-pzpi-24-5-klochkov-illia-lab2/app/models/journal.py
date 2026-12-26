from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, enum_column_type


class JournalKind(StrEnum):
    VENTILATION = "ventilation"
    CLEANING = "cleaning"


class JournalEntry(IdMixin, Base):
    __tablename__ = "journal_entries"
    __table_args__ = (
        CheckConstraint("ended_at >= started_at", name="ends_after_start"),
        # Повторне повідомлення вузла про ту саму дію не створює другого запису.
        UniqueConstraint("node_id", "kind", "started_at"),
        Index(None, "room_id", "started_at"),
    )

    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"))
    kind: Mapped[JournalKind] = mapped_column(enum_column_type(JournalKind))
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    node_id: Mapped[int | None] = mapped_column(ForeignKey("nodes.id", ondelete="SET NULL"))
    people_present: Mapped[bool] = mapped_column(default=False, server_default=false())
    note: Mapped[str] = mapped_column(String(500), default="", server_default="")
