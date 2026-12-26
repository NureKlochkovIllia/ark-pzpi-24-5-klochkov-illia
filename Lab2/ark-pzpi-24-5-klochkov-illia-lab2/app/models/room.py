import uuid

from sqlalchemy import CheckConstraint, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin

DEFAULT_OUTDOOR_CO2_PPM = 420


class Room(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint("plan_x BETWEEN 0 AND 1", name="plan_x_fraction"),
        CheckConstraint("plan_y BETWEEN 0 AND 1", name="plan_y_fraction"),
    )

    name: Mapped[str] = mapped_column(String(100), unique=True)
    floor: Mapped[int]
    description: Mapped[str] = mapped_column(String(500), default="")
    plan_x: Mapped[float | None]
    plan_y: Mapped[float | None]
    outdoor_co2_ppm: Mapped[int] = mapped_column(
        default=DEFAULT_OUTDOOR_CO2_PPM, server_default=text(str(DEFAULT_OUTDOOR_CO2_PPM))
    )
    qr_token: Mapped[uuid.UUID] = mapped_column(unique=True, default=uuid.uuid4)
