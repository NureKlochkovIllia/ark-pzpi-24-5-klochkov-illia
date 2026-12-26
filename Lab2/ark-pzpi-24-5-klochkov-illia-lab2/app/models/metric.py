from enum import StrEnum

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class MetricCode(StrEnum):
    CO2 = "co2"
    PM25 = "pm25"
    TEMPERATURE = "temperature"
    HUMIDITY = "humidity"


class Metric(Base):
    """Довідник показників; рядки додає міграція."""

    __tablename__ = "metrics"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    unit: Mapped[str] = mapped_column(String(16))
    min_value: Mapped[float]
    max_value: Mapped[float]

    def is_in_range(self, value: float) -> bool:
        return self.min_value <= value <= self.max_value
