"""Залежності FastAPI: сесія, час, поточний користувач або вузол, сервіси."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import AuthenticationError, PermissionDeniedError
from app.models.node import Node
from app.models.user import Role, User
from app.schemas.common import PageParams
from app.services.auth import AuthService
from app.services.nodes import NodeService

bearer_scheme = HTTPBearer(auto_error=False, description="JWT з POST /auth/login")
node_key_scheme = APIKeyHeader(name="X-Node-Key", auto_error=False, description="Ключ вузла")

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 1000

SessionDep = Annotated[AsyncSession, Depends(get_db)]


def get_now() -> datetime:
    """Поточний час винесено в залежність, щоб тести могли його замінити."""
    return datetime.now(UTC)


NowDep = Annotated[datetime, Depends(get_now)]


def get_page(
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0, le=2**31)] = 0,
) -> PageParams:
    return PageParams(limit=limit, offset=offset)


PageDep = Annotated[PageParams, Depends(get_page)]


def provide[ServiceT](service_class: type[ServiceT]) -> Callable[[AsyncSession], ServiceT]:
    """Будує залежність, що створює сервіс із сесією запиту."""

    def build(session: SessionDep) -> ServiceT:
        return service_class(session)

    return build


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    service: Annotated[AuthService, Depends(provide(AuthService))],
) -> User:
    if credentials is None:
        raise AuthenticationError("not_authenticated", "Потрібен токен доступу")
    return await service.get_user_by_token(credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(minimum: Role) -> Callable[[User], User]:
    """Пропускає користувачів із роллю, не нижчою за вказану."""

    def check(user: CurrentUser) -> User:
        if not user.role.includes(minimum):
            raise PermissionDeniedError("forbidden", "Недостатньо прав для цієї дії")
        return user

    return check


ViewerUser = Annotated[User, Depends(require_role(Role.VIEWER))]
OperatorUser = Annotated[User, Depends(require_role(Role.OPERATOR))]
AdminUser = Annotated[User, Depends(require_role(Role.ADMIN))]


async def get_current_node(
    key: Annotated[str | None, Depends(node_key_scheme)],
    service: Annotated[NodeService, Depends(provide(NodeService))],
) -> Node:
    if not key:
        raise AuthenticationError("not_authenticated", "Потрібен ключ вузла")
    return await service.authenticate(key)


CurrentNode = Annotated[Node, Depends(get_current_node)]
