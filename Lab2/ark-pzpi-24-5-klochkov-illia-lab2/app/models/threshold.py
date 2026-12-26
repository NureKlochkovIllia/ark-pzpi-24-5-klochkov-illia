from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, enum_column_type


class Direction(StrEnum):
    ABOVE = "above"
    BELOW = "below"


class Threshold(IdMixin, Base):
    __tablename__ = "thresholds"
    __table_args__ = (
        UniqueConstraint("room_id", "metric_code", "direction"),
        CheckConstraint("hysteresis > 0", name="positive_hysteresis"),
    )

    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"))
    metric_code: Mapped[str] = mapped_column(ForeignKey("metrics.code"))
    direction: Mapped[Direction] = mapped_column(enum_column_type(Direction))
    limit_value: Mapped[float]
    hysteresis: Mapped[float]
