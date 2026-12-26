from enum import StrEnum

from sqlalchemy import String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, enum_column_type


class Role(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"

    def includes(self, other: "Role") -> bool:
        """Старша роль має всі права молодших."""
        ranks = [Role.VIEWER, Role.OPERATOR, Role.ADMIN]
        return ranks.index(self) >= ranks.index(other)


class Locale(StrEnum):
    UK = "uk"
    EN = "en"


class User(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(60))
    role: Mapped[Role] = mapped_column(enum_column_type(Role))
    locale: Mapped[Locale] = mapped_column(enum_column_type(Locale), default=Locale.UK)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
