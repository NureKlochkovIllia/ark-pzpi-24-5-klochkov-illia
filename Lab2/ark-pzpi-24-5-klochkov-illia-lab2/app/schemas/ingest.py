"""Пакети від вузлів."""

from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.journal import JournalKind
from app.schemas.common import RequestModel, UtcDatetime, example

MAX_BATCH_SIZE = 100

# Лише числа: рядки й булеві значення вважаємо зламаними даними.
Reading = Annotated[float | None, Field(strict=True, allow_inf_nan=False)]

RECORD_EXAMPLE = {
    "at": "2026-12-23T10:42:30Z",
    "co2_ppm": 1180,
    "pm25_ugm3": 9.4,
    "temp_c": 23.1,
    "humidity": 41,
}


class MeasurementRecord(BaseModel):
    """Один запис вузла. Одиниця є частиною назви поля, null означає збій каналу."""

    model_config = ConfigDict(extra="forbid")

    at: UtcDatetime
    co2_ppm: Reading = None
    pm25_ugm3: Reading = None
    temp_c: Reading = None
    temp_f: Reading = None
    humidity: Reading = None

    @field_validator("at", mode="before")
    @classmethod
    def require_text_time(cls, value: object) -> object:
        # Без цієї перевірки число мовчки стало б часом Unix.
        if not isinstance(value, str):
            raise ValueError("час передають рядком ISO 8601")
        return value


class MeasurementBatch(RequestModel):
    """Записи перевіряються окремо, тому зламаний запис не відхиляє весь пакет."""

    firmware: str | None = Field(default=None, max_length=32)
    records: list[Any] = Field(
        max_length=MAX_BATCH_SIZE,
        json_schema_extra={"items": MeasurementRecord.model_json_schema()},
    )

    model_config = example({"firmware": "1.0.0", "records": [RECORD_EXAMPLE]})


class RejectedRecord(BaseModel):
    index: int
    reason: str = Field(
        description="unknown_unit, missing_time, time_in_future, no_values або invalid_value"
    )


class IngestResult(BaseModel):
    accepted: int
    duplicates: int
    rejected: list[RejectedRecord]

    model_config = example(
        {"accepted": 1, "duplicates": 0, "rejected": [{"index": 1, "reason": "unknown_unit"}]}
    )


class NodeJournalEvent(RequestModel):
    """Дія з кнопки вузла. Завершення надсилають із тим самим started_at."""

    kind: JournalKind = JournalKind.VENTILATION
    started_at: UtcDatetime
    ended_at: UtcDatetime | None = None

    model_config = example(
        {
            "kind": "ventilation",
            "started_at": "2026-12-23T10:45:00Z",
            "ended_at": "2026-12-23T11:00:00Z",
        }
    )

    @model_validator(mode="after")
    def check_period(self) -> Self:
        if self.ended_at is not None and self.ended_at < self.started_at:
            raise ValueError("ended_at раніше за started_at")
        return self
