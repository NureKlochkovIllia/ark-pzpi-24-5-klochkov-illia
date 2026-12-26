from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import AdminUser, CurrentUser, PageDep, provide, require_role
from app.models.user import Role
from app.routers.params import EntityId
from app.routers.responses import errors
from app.schemas.common import Page
from app.schemas.user import ProfileUpdate, UserCreate, UserExport, UserRead, UserUpdate
from app.services.users import UserService

router = APIRouter(prefix="/users", tags=["Користувачі"])

ServiceDep = Annotated[UserService, Depends(provide(UserService))]
ADMIN_ONLY = [Depends(require_role(Role.ADMIN))]


@router.get("/me", response_model=UserRead, summary="Мій профіль", responses=errors(401))
async def get_profile(user: CurrentUser):
    return user


@router.patch(
    "/me", response_model=UserRead, summary="Змінити мій профіль", responses=errors(401, 422)
)
async def update_profile(data: ProfileUpdate, user: CurrentUser, service: ServiceDep):
    return await service.update_profile(user, data)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити мій обліковий запис",
    responses=errors(401, 409),
)
async def delete_profile(user: CurrentUser, service: ServiceDep) -> None:
    """Записи журналу зберігаються без посилання на користувача."""
    await service.delete_account(user)


@router.get(
    "/me/export", response_model=UserExport, summary="Копія моїх даних", responses=errors(401)
)
async def export_profile(user: CurrentUser, service: ServiceDep):
    return await service.export(user)


@router.get(
    "",
    response_model=Page[UserRead],
    summary="Список користувачів",
    responses=errors(401, 403, 422),
)
async def list_users(page: PageDep, admin: AdminUser, service: ServiceDep):
    items, total = await service.list_users(page, admin)
    return {"items": items, "total": total}


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=ADMIN_ONLY,
    summary="Створити користувача",
    responses=errors(401, 403, 409, 422),
)
async def create_user(data: UserCreate, service: ServiceDep):
    return await service.create(data)


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    dependencies=ADMIN_ONLY,
    summary="Змінити користувача",
    responses=errors(401, 403, 404, 409, 422),
)
async def update_user(user_id: EntityId, data: UserUpdate, service: ServiceDep):
    return await service.update(user_id, data)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=ADMIN_ONLY,
    summary="Видалити користувача",
    responses=errors(401, 403, 404, 409, 422),
)
async def delete_user(user_id: EntityId, service: ServiceDep) -> None:
    await service.delete(user_id)
