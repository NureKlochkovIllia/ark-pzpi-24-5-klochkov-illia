from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.deps import CurrentNode, NowDep, provide
from app.routers.responses import errors
from app.schemas.ingest import IngestResult, MeasurementBatch, NodeJournalEvent
from app.schemas.journal import JournalEntryRead
from app.services.ingest import IngestService

router = APIRouter(prefix="/ingest", tags=["Приймання від вузлів"])

ServiceDep = Annotated[IngestService, Depends(provide(IngestService))]


@router.post(
    "/measurements",
    response_model=IngestResult,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Прийняти пакет вимірювань",
    responses=errors(401, 422),
)
async def ingest_measurements(
    batch: MeasurementBatch, node: CurrentNode, service: ServiceDep, now: NowDep
):
    """До 100 записів. Повтор пакета не створює дублікатів."""
    return await service.ingest_measurements(node, batch, now)


@router.post(
    "/journal",
    response_model=JournalEntryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Записати дію з кнопки вузла",
    responses=errors(401, 422)
    | {200: {"model": JournalEntryRead, "description": "Запис уже був; за потреби завершено"}},
)
async def ingest_journal(
    event: NodeJournalEvent,
    node: CurrentNode,
    service: ServiceDep,
    now: NowDep,
    response: Response,
):
    entry, is_new = await service.ingest_journal(node, event, now)
    response.status_code = status.HTTP_201_CREATED if is_new else status.HTTP_200_OK
    return entry
