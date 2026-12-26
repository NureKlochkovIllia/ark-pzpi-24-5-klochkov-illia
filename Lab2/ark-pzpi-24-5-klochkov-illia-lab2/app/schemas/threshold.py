from typing import Annotated, Self

from pydantic import Field, model_validator

from app.models.metric import MetricCode
from app.models.threshold import Direction
from app.schemas.common import ReadModel, RequestModel, example

THRESHOLD_EXAMPLE = {
    "metric_code": "co2",
    "direction": "above",
    "limit_value": 1000,
    "hysteresis": 100,
}


class ThresholdItem(RequestModel):
    metric_code: MetricCode
    direction: Direction
    limit_value: Annotated[float, Field(allow_inf_nan=False)]
    hysteresis: Annotated[float, Field(gt=0, allow_inf_nan=False)]

    model_config = example(THRESHOLD_EXAMPLE)


class ThresholdsReplace(RequestModel):
    """Повний набір порогів приміщення, що замінює попередній."""

    items: list[ThresholdItem]

    model_config = example({"items": [THRESHOLD_EXAMPLE]})

    @model_validator(mode="after")
    def reject_repeated_pairs(self) -> Self:
        pairs = {(item.metric_code, item.direction) for item in self.items}
        if len(pairs) != len(self.items):
            raise ValueError("на показник і напрям дозволено один поріг")
        return self


class ThresholdRead(ReadModel):
    metric_code: MetricCode
    direction: Direction
    limit_value: float
    hysteresis: float

    model_config = example(THRESHOLD_EXAMPLE)
