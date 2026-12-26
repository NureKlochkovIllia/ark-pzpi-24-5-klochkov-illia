"""Паролі, токени доступу та ключі вузлів."""

import hashlib
import secrets
from datetime import datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.errors import AuthenticationError

JWT_ALGORITHM = "HS256"
# bcrypt враховує лише перші 72 байти, тому довші паролі не приймаємо.
PASSWORD_MAX_BYTES = 72
NODE_KEY_BYTES = 32


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)
    return bcrypt.hashpw(password.encode(), salt).decode()


def verify_password(password: str, password_hash: str) -> bool:
    encoded = password.encode()
    if len(encoded) > PASSWORD_MAX_BYTES:
        return False
    return bcrypt.checkpw(encoded, password_hash.encode())


def create_access_token(user_id: int, now: datetime) -> str:
    settings = get_settings()
    expires_at = now + timedelta(minutes=settings.jwt_ttl_minutes)
    claims = {"sub": str(user_id), "iat": now, "exp": expires_at}
    return jwt.encode(claims, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def read_access_token(token: str) -> int:
    """Повертає ідентифікатор користувача з чинного токена."""
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as error:
        raise AuthenticationError("invalid_token", "Токен недійсний або прострочений") from error


def generate_node_key() -> str:
    return secrets.token_urlsafe(NODE_KEY_BYTES)


def hash_node_key(key: str) -> str:
    """Ключ має 256 випадкових бітів, тому повільне хешування, як для паролів, не потрібне."""
    return hashlib.sha256(key.encode()).hexdigest()
