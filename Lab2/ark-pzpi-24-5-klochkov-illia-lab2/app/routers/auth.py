from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.deps import NowDep, provide
from app.routers.responses import errors
from app.schemas.user import LoginRequest, TokenRead
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["Вхід"])

ServiceDep = Annotated[AuthService, Depends(provide(AuthService))]


@router.post("/login", response_model=TokenRead, summary="Увійти", responses=errors(401, 422))
async def login(data: LoginRequest, service: ServiceDep, now: NowDep):
    """Повертає JWT за поштою та паролем."""
    return await service.login(data, now)
