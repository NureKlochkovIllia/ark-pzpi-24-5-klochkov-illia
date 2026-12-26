import uuid
from typing import Annotated

from pydantic import Field

from app.models.room import DEFAULT_OUTDOOR_CO2_PPM
from app.schemas.common import PatchModel, ReadModel, RequestModel, UtcDatetime, example

RoomName = Annotated[str, Field(min_length=1, max_length=100)]
Floor = Annotated[int, Field(ge=-10, le=200)]
Description = Annotated[str, Field(max_length=500)]
PlanFraction = Annotated[float, Field(ge=0, le=1)]
OutdoorCo2 = Annotated[int, Field(ge=300, le=1000)]

ROOM_EXAMPLE = {
    "name": "Аудиторія 101",
    "floor": 1,
    "description": "Лекційна",
    "plan_x": 0.25,
    "plan_y": 0.4,
    "outdoor_co2_ppm": 420,
}


class RoomCreate(RequestModel):
    name: RoomName
    floor: Floor
    description: Description = ""
    plan_x: PlanFraction | None = None
    plan_y: PlanFraction | None = None
    outdoor_co2_ppm: OutdoorCo2 = DEFAULT_OUTDOOR_CO2_PPM

    model_config = example(ROOM_EXAMPLE)


class RoomUpdate(PatchModel):
    nullable_fields = frozenset({"plan_x", "plan_y"})

    name: RoomName | None = None
    floor: Floor | None = None
    description: Description | None = None
    plan_x: PlanFraction | None = None
    plan_y: PlanFraction | None = None
    outdoor_co2_ppm: OutdoorCo2 | None = None

    model_config = example({"floor": 2, "plan_x": None})


class RoomRead(ReadModel):
    id: int
    name: str
    floor: int
    description: str
    plan_x: float | None
    plan_y: float | None
    outdoor_co2_ppm: int
    qr_token: uuid.UUID
    created_at: UtcDatetime

    model_config = example(
        ROOM_EXAMPLE
        | {
            "id": 1,
            "qr_token": "0b6f3c1e-6a53-4f43-9a2e-1f0f2a0f7b11",
            "created_at": "2026-12-23T10:00:00Z",
        }
    )
