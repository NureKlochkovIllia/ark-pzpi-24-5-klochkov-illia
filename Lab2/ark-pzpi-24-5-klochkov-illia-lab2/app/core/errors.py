"""Помилки предметної області. Про HTTP вони не знають: коди відповіді призначає main.py."""


class AppError(Exception):
    """Очікувана помилка з машинним кодом і повідомленням для людини."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class AuthenticationError(AppError):
    """Особу користувача або вузла не підтверджено."""


class PermissionDeniedError(AppError):
    """Роль не дозволяє дію."""


class NotFoundError(AppError):
    """Запитаного запису немає."""


class ConflictError(AppError):
    """Дія суперечить наявним даним."""


class InvalidDataError(AppError):
    """Дані правильні за формою, але порушують правило предметної області."""
