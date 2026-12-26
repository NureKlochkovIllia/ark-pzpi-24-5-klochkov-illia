from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import NowDep, OperatorUser, PageDep, provide, require_role
from app.models.user import Role
from app.routers.params import EntityId
from app.routers.responses import errors
from app.schemas.common import Page
from app.schemas.journal import JournalEntryCreate, JournalEntryRead, JournalEntryUpdate
from app.services.journal import JournalService

router = APIRouter(tags=["Журнал"])

ServiceDep = Annotated[JournalService, Depends(provide(JournalService))]
OPERATORS = [Depends(require_role(Role.OPERATOR))]


@router.get(
    "/rooms/{room_id}/journal",
    response_model=Page[JournalEntryRead],
    dependencies=OPERATORS,
    summary="Журнал приміщення",
    responses=errors(401, 403, 404, 422),
)
async def list_entries(room_id: EntityId, page: PageDep, service: ServiceDep):
    items, total = await service.list_for_room(room_id, page)
    return {"items": items, "total": total}


@router.post(
    "/rooms/{room_id}/journal",
    response_model=JournalEntryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Додати запис",
    responses=errors(401, 403, 404, 422),
)
async def create_entry(
    room_id: EntityId,
    data: JournalEntryCreate,
    user: OperatorUser,
    service: ServiceDep,
    now: NowDep,
):
    return await service.create(room_id, data, user, now)


@router.patch(
    "/journal/{entry_id}",
    response_model=JournalEntryRead,
    dependencies=OPERATORS,
    summary="Змінити або завершити запис",
    responses=errors(401, 403, 404, 422),
)
async def update_entry(entry_id: EntityId, data: JournalEntryUpdate, service: ServiceDep):
    return await service.update(entry_id, data)
