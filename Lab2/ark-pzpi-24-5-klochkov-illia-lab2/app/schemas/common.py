"""Спільні типи запитів і відповідей."""

from datetime import UTC, datetime
from typing import Annotated, ClassVar, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    field_validator,
    model_validator,
)

# Найбільше значення bigint: більші числа БД не прийме.
MAX_ID = 2**63 - 1


def to_utc(value: datetime) -> datetime:
    try:
        return value.astimezone(UTC)
    except OverflowError as error:
        raise ValueError("час поза підтримуваним діапазоном") from error


# Увесь час зберігається й віддається в UTC із суфіксом Z.
UtcDatetime = Annotated[AwareDatetime, AfterValidator(to_utc)]


def example(value: dict) -> ConfigDict:
    """Приклад для OpenAPI."""
    return ConfigDict(json_schema_extra={"examples": [value]})


class ReadModel(BaseModel):
    """Відповідь, що будується з об'єкта бази даних."""

    model_config = ConfigDict(from_attributes=True)


class RequestModel(BaseModel):
    """Запит; невідомі поля відхиляються, щоб друкарська помилка не минула мовчки."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("*", mode="before")
    @classmethod
    def reject_null_character(cls, value: object) -> object:
        # PostgreSQL не зберігає U+0000 у тексті: без перевірки запит закінчився б помилкою 500.
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("рядок містить недозволений символ U+0000")
        return value


class PatchModel(RequestModel):
    """Часткова зміна: пропущене поле не чіпаємо, а null дозволено лише для nullable-полів."""

    nullable_fields: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def reject_explicit_nulls(self) -> Self:
        for name in self.model_fields_set - self.nullable_fields:
            if getattr(self, name) is None:
                raise ValueError(f"поле {name} не може бути null")
        return self

    def changes(self) -> dict:
        return self.model_dump(exclude_unset=True)


class PageParams(BaseModel):
    limit: int
    offset: int


class Page[ItemT](BaseModel):
    items: list[ItemT]
    total: int


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody

    model_config = example(
        {"error": {"code": "room_not_found", "message": "Приміщення не знайдено"}}
    )
