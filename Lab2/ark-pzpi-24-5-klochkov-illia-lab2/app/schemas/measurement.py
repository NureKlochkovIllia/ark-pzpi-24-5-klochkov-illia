from app.models.measurement import MeasurementStatus
from app.schemas.common import ReadModel, UtcDatetime, example


class MetricRead(ReadModel):
    code: str
    unit: str
    min_value: float
    max_value: float

    model_config = example({"code": "co2", "unit": "ppm", "min_value": 300, "max_value": 10000})


class MeasurementRead(ReadModel):
    id: int
    node_id: int
    room_id: int
    metric_code: str
    measured_at: UtcDatetime
    value: float
    status: MeasurementStatus
    received_at: UtcDatetime

    model_config = example(
        {
            "id": 10,
            "node_id": 1,
            "room_id": 1,
            "metric_code": "co2",
            "measured_at": "2026-12-23T10:42:30Z",
            "value": 1180,
            "status": "valid",
            "received_at": "2026-12-23T10:42:31Z",
        }
    )


class LatestValue(ReadModel):
    """Останнє значення показника; без даних поля значення порожні."""

    metric_code: str
    unit: str
    value: float | None
    measured_at: UtcDatetime | None
    status: MeasurementStatus | None
    is_stale: bool


class LatestRead(ReadModel):
    room_id: int
    items: list[LatestValue]

    model_config = example(
        {
            "room_id": 1,
            "items": [
                {
                    "metric_code": "co2",
                    "unit": "ppm",
                    "value": 1180,
                    "measured_at": "2026-12-23T10:42:30Z",
                    "status": "valid",
                    "is_stale": False,
                }
            ],
        }
    )
