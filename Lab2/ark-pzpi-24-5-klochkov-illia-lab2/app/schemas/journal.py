from typing import Annotated

from pydantic import Field

from app.models.journal import JournalKind
from app.schemas.common import PatchModel, ReadModel, RequestModel, UtcDatetime, example

Note = Annotated[str, Field(max_length=500)]

ENTRY_EXAMPLE = {
    "kind": "ventilation",
    "started_at": "2026-12-23T10:45:00Z",
    "ended_at": None,
    "people_present": True,
    "note": "Відчинено два вікна",
}


class JournalEntryCreate(RequestModel):
    kind: JournalKind
    started_at: UtcDatetime | None = Field(default=None, description="За замовчуванням зараз")
    ended_at: UtcDatetime | None = None
    people_present: bool = False
    note: Note = ""

    model_config = example(ENTRY_EXAMPLE)


class JournalEntryUpdate(PatchModel):
    nullable_fields = frozenset({"ended_at"})

    kind: JournalKind | None = None
    started_at: UtcDatetime | None = None
    ended_at: UtcDatetime | None = None
    people_present: bool | None = None
    note: Note | None = None

    model_config = example({"ended_at": "2026-12-23T11:00:00Z"})


class JournalEntryRead(ReadModel):
    id: int
    room_id: int
    kind: JournalKind
    started_at: UtcDatetime
    ended_at: UtcDatetime | None
    user_id: int | None
    node_id: int | None
    people_present: bool
    note: str

    model_config = example(ENTRY_EXAMPLE | {"id": 5, "room_id": 1, "user_id": 2, "node_id": None})
