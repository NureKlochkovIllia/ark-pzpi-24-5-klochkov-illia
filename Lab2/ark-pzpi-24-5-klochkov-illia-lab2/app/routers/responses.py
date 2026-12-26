"""Описи відповідей із помилками для OpenAPI."""

from app.schemas.common import ErrorResponse

DESCRIPTIONS = {
    401: "Особу не підтверджено",
    403: "Недостатньо прав",
    404: "Запис не знайдено",
    409: "Конфлікт із наявними даними",
    422: "Хибні дані",
}


def errors(*status_codes: int) -> dict:
    return {
        code: {"model": ErrorResponse, "description": DESCRIPTIONS[code]} for code in status_codes
    }
