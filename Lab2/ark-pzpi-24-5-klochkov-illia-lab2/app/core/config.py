"""Налаштування застосунку зі змінних середовища."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings
from sqlalchemy import URL


class Settings(BaseSettings):
    """Параметри, що відрізняються між середовищами; секрети не мають значень за замовчуванням."""

    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "airq"
    db_password: str
    db_name: str = "airq"
    jwt_secret: str = Field(min_length=32)
    jwt_ttl_minutes: int = Field(default=60, gt=0)
    bcrypt_rounds: int = Field(default=12, ge=4, le=15)

    def database_url(self, database: str | None = None) -> URL:
        """Складає URL через URL.create, щоб спецсимволи пароля не ламали рядок."""
        return URL.create(
            "postgresql+asyncpg",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=database or self.db_name,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
