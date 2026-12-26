from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.deps import provide, require_role
from app.models.user import Role
from app.routers.params import EntityId
from app.routers.responses import errors
from app.schemas.common import Page
from app.schemas.threshold import ThresholdRead, ThresholdsReplace
from app.services.thresholds import ThresholdService

router = APIRouter(prefix="/rooms/{room_id}/thresholds", tags=["Пороги"])

ServiceDep = Annotated[ThresholdService, Depends(provide(ThresholdService))]


@router.get(
    "",
    response_model=Page[ThresholdRead],
    dependencies=[Depends(require_role(Role.VIEWER))],
    summary="Пороги приміщення",
    responses=errors(401, 404, 422),
)
async def list_thresholds(room_id: EntityId, service: ServiceDep):
    items = await service.list_for_room(room_id)
    return {"items": items, "total": len(items)}


@router.put(
    "",
    response_model=Page[ThresholdRead],
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="Замінити пороги приміщення",
    responses=errors(401, 403, 404, 422),
)
async def replace_thresholds(room_id: EntityId, data: ThresholdsReplace, service: ServiceDep):
    items = await service.replace(room_id, data)
    return {"items": items, "total": len(items)}
