"""Застосунок FastAPI та перетворення помилок на відповіді."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.errors import (
    AppError,
    AuthenticationError,
    ConflictError,
    InvalidDataError,
    NotFoundError,
    PermissionDeniedError,
)
from app.routers import auth, ingest, journal, measurements, nodes, rooms, thresholds, users

API_PREFIX = "/api/v1"

ERROR_STATUSES = {
    AuthenticationError: status.HTTP_401_UNAUTHORIZED,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
    InvalidDataError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


def error_response(status_code: int, code: str, message: str, **extra) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message, **extra}}, status_code)


async def handle_app_error(request: Request, error: AppError) -> JSONResponse:
    return error_response(ERROR_STATUSES[type(error)], error.code, error.message)


async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    # Надіслані значення не повертаємо: серед них можуть бути паролі.
    details = [{"loc": list(item["loc"]), "message": item["msg"]} for item in error.errors()]
    return error_response(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "validation_error",
        "Дані запиту хибні",
        details=details,
    )


async def handle_http_error(request: Request, error: HTTPException) -> JSONResponse:
    """Помилки маршрутизації (невідомий шлях, метод) у тому самому форматі."""
    code = "not_found" if error.status_code == status.HTTP_404_NOT_FOUND else "http_error"
    response = error_response(error.status_code, code, str(error.detail))
    response.headers.update(error.headers or {})
    return response


def create_app() -> FastAPI:
    app = FastAPI(
        title="Моніторинг якості повітря",
        version="1.0.0",
        description="API для приміщень, вузлів, вимірювань і журналу дій.",
    )
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(HTTPException, handle_http_error)
    for module in (auth, users, rooms, nodes, thresholds, measurements, journal, ingest):
        app.include_router(module.router, prefix=API_PREFIX)
    return app


app = create_app()
