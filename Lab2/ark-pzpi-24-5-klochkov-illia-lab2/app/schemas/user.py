from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, model_validator

from app.core.security import PASSWORD_MAX_BYTES
from app.models.user import Locale, Role
from app.schemas.common import PatchModel, ReadModel, RequestModel, UtcDatetime, example
from app.schemas.journal import JournalEntryRead

PASSWORD_MIN_LENGTH = 8


def check_password_size(password: str) -> str:
    if len(password.encode()) > PASSWORD_MAX_BYTES:
        raise ValueError(f"пароль довший за {PASSWORD_MAX_BYTES} байти")
    return password


# Регістр пошти не має значення, тому зберігаємо її в нижньому.
Email = Annotated[EmailStr, AfterValidator(str.lower)]
Password = Annotated[
    str, Field(min_length=PASSWORD_MIN_LENGTH), AfterValidator(check_password_size)
]
FullName = Annotated[str, Field(min_length=1, max_length=100)]


class LoginRequest(RequestModel):
    email: Email
    password: str

    model_config = example({"email": "admin@airq.example.com", "password": "ваш-пароль"})


class UserRead(ReadModel):
    id: int
    email: str
    full_name: str
    role: Role
    locale: Locale
    is_active: bool
    created_at: UtcDatetime

    model_config = example(
        {
            "id": 1,
            "email": "admin@airq.example.com",
            "full_name": "Олена Коваль",
            "role": "admin",
            "locale": "uk",
            "is_active": True,
            "created_at": "2026-12-23T10:00:00Z",
        }
    )


class TokenRead(ReadModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Строк дії в секундах")
    user: UserRead


class UserCreate(RequestModel):
    email: Email
    full_name: FullName
    password: Password
    role: Role
    locale: Locale = Locale.UK

    model_config = example(
        {
            "email": "operator@airq.example.com",
            "full_name": "Ігор Бондар",
            "password": "надійний-пароль",
            "role": "operator",
            "locale": "uk",
        }
    )


class UserUpdate(PatchModel):
    email: Email | None = None
    full_name: FullName | None = None
    password: Password | None = None
    role: Role | None = None
    locale: Locale | None = None
    is_active: bool | None = None

    model_config = example({"role": "viewer", "is_active": False})


class ProfileUpdate(PatchModel):
    """Зміна власного профілю; для нового пароля потрібен поточний."""

    full_name: FullName | None = None
    locale: Locale | None = None
    password: Password | None = None
    current_password: str | None = None

    model_config = example({"full_name": "Ігор Бондар", "locale": "en"})

    @model_validator(mode="after")
    def require_current_password(self) -> "ProfileUpdate":
        if self.password is not None and self.current_password is None:
            raise ValueError("щоб змінити пароль, укажіть current_password")
        return self


class UserExport(ReadModel):
    """Копія персональних даних користувача."""

    user: UserRead
    journal_entries: list[JournalEntryRead]
