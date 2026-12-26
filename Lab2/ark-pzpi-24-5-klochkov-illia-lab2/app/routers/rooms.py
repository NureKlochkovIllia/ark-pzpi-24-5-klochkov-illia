import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import PageDep, ViewerUser, provide, require_role
from app.models.user import Role
from app.routers.params import EntityId
from app.routers.responses import errors
from app.schemas.common import Page
from app.schemas.room import RoomCreate, RoomRead, RoomUpdate
from app.services.rooms import RoomService

router = APIRouter(prefix="/rooms", tags=["Приміщення"])

ServiceDep = Annotated[RoomService, Depends(provide(RoomService))]
VIEWERS = [Depends(require_role(Role.VIEWER))]
ADMIN_ONLY = [Depends(require_role(Role.ADMIN))]


@router.get(
    "", response_model=Page[RoomRead], summary="Список приміщень", responses=errors(401, 422)
)
async def list_rooms(page: PageDep, user: ViewerUser, service: ServiceDep):
    """Назви впорядковані за правилами мови користувача."""
    items, total = await service.list_rooms(page, user)
    return {"items": items, "total": total}


@router.get(
    "/by-qr/{token}",
    response_model=RoomRead,
    dependencies=VIEWERS,
    summary="Приміщення за QR-кодом",
    responses=errors(401, 404, 422),
)
async def get_room_by_qr(token: uuid.UUID, service: ServiceDep):
    return await service.get_by_qr_token(token)


@router.get(
    "/{room_id}",
    response_model=RoomRead,
    dependencies=VIEWERS,
    summary="Приміщення",
    responses=errors(401, 404, 422),
)
async def get_room(room_id: EntityId, service: ServiceDep):
    return await service.get(room_id)


@router.post(
    "",
    response_model=RoomRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=ADMIN_ONLY,
    summary="Створити приміщення",
    responses=errors(401, 403, 409, 422),
)
async def create_room(data: RoomCreate, service: ServiceDep):
    """Нове приміщення отримує початкові пороги."""
    return await service.create(data)


@router.patch(
    "/{room_id}",
    response_model=RoomRead,
    dependencies=ADMIN_ONLY,
    summary="Змінити приміщення",
    responses=errors(401, 403, 404, 409, 422),
)
async def update_room(room_id: EntityId, data: RoomUpdate, service: ServiceDep):
    return await service.update(room_id, data)


@router.delete(
    "/{room_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=ADMIN_ONLY,
    summary="Видалити приміщення",
    responses=errors(401, 403, 404, 409, 422),
)
async def delete_room(room_id: EntityId, service: ServiceDep) -> None:
    """Приміщення з вузлами, вимірюваннями або журналом не видаляється."""
    await service.delete(room_id)
