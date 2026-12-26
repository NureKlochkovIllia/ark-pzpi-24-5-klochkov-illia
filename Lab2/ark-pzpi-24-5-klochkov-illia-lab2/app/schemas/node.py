from typing import Annotated

from pydantic import Field

from app.schemas.common import (
    MAX_ID,
    PatchModel,
    ReadModel,
    RequestModel,
    UtcDatetime,
    example,
)

RoomId = Annotated[int, Field(ge=1, le=MAX_ID)]
Serial = Annotated[str, Field(min_length=1, max_length=64)]
NodeName = Annotated[str, Field(min_length=1, max_length=100)]

NODE_EXAMPLE = {"room_id": 1, "serial": "AQ-0001", "name": "Вузол біля вікна"}


class NodeCreate(RequestModel):
    room_id: RoomId
    serial: Serial
    name: NodeName
    is_active: bool = True

    model_config = example(NODE_EXAMPLE)


class NodeUpdate(PatchModel):
    room_id: RoomId | None = None
    serial: Serial | None = None
    name: NodeName | None = None
    is_active: bool | None = None

    model_config = example({"room_id": 2, "is_active": False})


class NodeRead(ReadModel):
    id: int
    room_id: int
    serial: str
    name: str
    firmware_version: str | None
    last_seen_at: UtcDatetime | None
    is_active: bool

    model_config = example(
        NODE_EXAMPLE
        | {
            "id": 1,
            "firmware_version": "1.0.0",
            "last_seen_at": "2026-12-23T10:42:30Z",
            "is_active": True,
        }
    )


class NodeWithKey(NodeRead):
    """Відповідь зі створенням або заміною ключа: ключ показується лише один раз."""

    api_key: str

    model_config = example(
        NODE_EXAMPLE
        | {
            "id": 1,
            "firmware_version": None,
            "last_seen_at": None,
            "is_active": True,
            "api_key": "випадковий-ключ-вузла",
        }
    )
