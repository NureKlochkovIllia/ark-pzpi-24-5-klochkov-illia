"""Розбір записів вузла: чисті функції без бази даних."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from pydantic import ValidationError

from app.models.metric import MetricCode
from app.schemas.ingest import MeasurementRecord

# Запас на розбіжність годинників вузла та сервера.
MAX_CLOCK_SKEW = timedelta(minutes=5)

FIELD_METRICS = {
    "co2_ppm": MetricCode.CO2,
    "pm25_ugm3": MetricCode.PM25,
    "temp_c": MetricCode.TEMPERATURE,
    "temp_f": MetricCode.TEMPERATURE,
    "humidity": MetricCode.HUMIDITY,
}


class RecordRejectedError(Exception):
    """Запис не можна прийняти; reason потрапляє у відповідь вузлу."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class ParsedRecord:
    measured_at: datetime
    values: dict[MetricCode, float]


def fahrenheit_to_celsius(value: float) -> float:
    return (value - 32) * 5 / 9


def parse_record(raw: object, now: datetime) -> ParsedRecord:
    record = _validate(raw)
    if record.at > now + MAX_CLOCK_SKEW:
        raise RecordRejectedError("time_in_future")
    values = _collect_values(record)
    if not values:
        raise RecordRejectedError("no_values")
    return ParsedRecord(measured_at=record.at, values=values)


def _validate(raw: object) -> MeasurementRecord:
    try:
        return MeasurementRecord.model_validate(raw)
    except ValidationError as error:
        raise RecordRejectedError(_rejection_reason(raw, error)) from error


def _rejection_reason(raw: object, error: ValidationError) -> str:
    if not isinstance(raw, dict):
        return "invalid_value"
    if any(item["type"] == "extra_forbidden" for item in error.errors()):
        return "unknown_unit"
    if raw.get("at") is None:
        return "missing_time"
    return "invalid_value"


def _collect_values(record: MeasurementRecord) -> dict[MetricCode, float]:
    """Переводить поля з одиницями у показники; канали з null пропускає."""
    # Дві температури в одному записі суперечать одна одній.
    if record.temp_c is not None and record.temp_f is not None:
        raise RecordRejectedError("invalid_value")
    values = {}
    for field, metric_code in FIELD_METRICS.items():
        value = getattr(record, field)
        if value is None:
            continue
        values[metric_code] = fahrenheit_to_celsius(value) if field == "temp_f" else value
    return values
