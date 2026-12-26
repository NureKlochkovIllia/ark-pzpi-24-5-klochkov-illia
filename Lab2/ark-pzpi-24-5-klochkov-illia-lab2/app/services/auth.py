import asyncio
from datetime import datetime
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AuthenticationError
from app.core.security import (
    create_access_token,
    hash_password,
    read_access_token,
    verify_password,
)
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.user import LoginRequest, TokenRead, UserRead

SECONDS_PER_MINUTE = 60


@lru_cache
def _placeholder_hash() -> str:
    """Для невідомої пошти хеш теж перевіряється, щоб час відповіді її не видавав."""
    return hash_password("placeholder-password")


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.users = UserRepository(session)

    async def login(self, data: LoginRequest, now: datetime) -> TokenRead:
        user = await self.users.find_by_email(data.email)
        password_hash = user.password_hash if user else _placeholder_hash()
        # bcrypt навмисно повільний, тому не блокуємо ним цикл подій.
        matches = await asyncio.to_thread(verify_password, data.password, password_hash)
        if user is None or not matches or not user.is_active:
            raise AuthenticationError("invalid_credentials", "Неправильна пошта або пароль")
        return TokenRead(
            access_token=create_access_token(user.id, now),
            expires_in=get_settings().jwt_ttl_minutes * SECONDS_PER_MINUTE,
            user=UserRead.model_validate(user),
        )

    async def get_user_by_token(self, token: str) -> User:
        user = await self.users.get(read_access_token(token))
        if user is None or not user.is_active:
            raise AuthenticationError("invalid_token", "Обліковий запис недоступний")
        return user
