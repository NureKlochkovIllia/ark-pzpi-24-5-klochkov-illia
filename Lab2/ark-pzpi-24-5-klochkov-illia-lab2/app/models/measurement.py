from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, enum_column_type


class MeasurementStatus(StrEnum):
    VALID = "valid"
    SUSPECT = "suspect"
    FAULTY = "faulty"


class Measurement(IdMixin, Base):
    __tablename__ = "measurements"
    __table_args__ = (
        # Обмеження робить повторне надсилання пакета безпечним.
        UniqueConstraint("node_id", "metric_code", "measured_at"),
        Index(None, "room_id", "metric_code", "measured_at"),
    )

    node_id: Mapped[int] = mapped_column(ForeignKey("nodes.id", ondelete="RESTRICT"))
    # Приміщення зберігається тут, бо вузол можуть перенести в інше.
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"))
    metric_code: Mapped[str] = mapped_column(ForeignKey("metrics.code"))
    measured_at: Mapped[datetime]
    value: Mapped[float]
    status: Mapped[MeasurementStatus] = mapped_column(enum_column_type(MeasurementStatus))
    received_at: Mapped[datetime] = mapped_column(server_default=func.now())
