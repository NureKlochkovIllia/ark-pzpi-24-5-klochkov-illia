from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.deps import NowDep, PageDep, provide, require_role
from app.models.metric import MetricCode
from app.models.user import Role
from app.routers.params import EntityId
from app.routers.responses import errors
from app.schemas.common import Page, UtcDatetime
from app.schemas.measurement import LatestRead, MeasurementRead, MetricRead
from app.services.measurements import MeasurementService

router = APIRouter(tags=["Вимірювання"], dependencies=[Depends(require_role(Role.VIEWER))])

ServiceDep = Annotated[MeasurementService, Depends(provide(MeasurementService))]


@router.get("/metrics", response_model=Page[MetricRead], summary="Показники", responses=errors(401))
async def list_metrics(service: ServiceDep):
    items = await service.list_metrics()
    return {"items": items, "total": len(items)}


@router.get(
    "/rooms/{room_id}/measurements",
    response_model=Page[MeasurementRead],
    summary="Вимірювання приміщення",
    responses=errors(401, 404, 422),
)
async def list_measurements(
    room_id: EntityId,
    page: PageDep,
    service: ServiceDep,
    metric: MetricCode | None = None,
    since: Annotated[UtcDatetime | None, Query(alias="from")] = None,
    until: Annotated[UtcDatetime | None, Query(alias="to")] = None,
):
    """Від найстаріших до найновіших; межі періоду включно."""
    items, total = await service.history(room_id, page, metric, since, until)
    return {"items": items, "total": total}


@router.get(
    "/rooms/{room_id}/latest",
    response_model=LatestRead,
    summary="Останні значення",
    responses=errors(401, 404, 422),
)
async def get_latest(room_id: EntityId, service: ServiceDep, now: NowDep):
    """Значення застаріле, якщо вузол або окремий датчик мовчить понад 90 секунд."""
    return await service.latest(room_id, now)
