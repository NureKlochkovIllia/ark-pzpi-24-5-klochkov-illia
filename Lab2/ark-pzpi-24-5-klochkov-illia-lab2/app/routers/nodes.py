from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import AdminUser, PageDep, provide, require_role
from app.models.user import Role
from app.routers.params import EntityId
from app.routers.responses import errors
from app.schemas.common import Page
from app.schemas.node import NodeCreate, NodeRead, NodeUpdate, NodeWithKey
from app.services.nodes import NodeService

router = APIRouter(prefix="/nodes", tags=["Вузли"])

ServiceDep = Annotated[NodeService, Depends(provide(NodeService))]
ADMIN_ONLY = [Depends(require_role(Role.ADMIN))]


@router.get(
    "", response_model=Page[NodeRead], summary="Список вузлів", responses=errors(401, 403, 422)
)
async def list_nodes(page: PageDep, admin: AdminUser, service: ServiceDep):
    items, total = await service.list_nodes(page, admin)
    return {"items": items, "total": total}


@router.post(
    "",
    response_model=NodeWithKey,
    status_code=status.HTTP_201_CREATED,
    dependencies=ADMIN_ONLY,
    summary="Зареєструвати вузол",
    responses=errors(401, 403, 404, 409, 422),
)
async def create_node(data: NodeCreate, service: ServiceDep):
    """Ключ вузла повертається лише в цій відповіді."""
    return await service.create(data)


@router.patch(
    "/{node_id}",
    response_model=NodeRead,
    dependencies=ADMIN_ONLY,
    summary="Змінити вузол",
    responses=errors(401, 403, 404, 409, 422),
)
async def update_node(node_id: EntityId, data: NodeUpdate, service: ServiceDep):
    return await service.update(node_id, data)


@router.delete(
    "/{node_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=ADMIN_ONLY,
    summary="Видалити вузол",
    responses=errors(401, 403, 404, 409, 422),
)
async def delete_node(node_id: EntityId, service: ServiceDep) -> None:
    await service.delete(node_id)


@router.post(
    "/{node_id}/rotate-key",
    response_model=NodeWithKey,
    dependencies=ADMIN_ONLY,
    summary="Замінити ключ вузла",
    responses=errors(401, 403, 404, 422),
)
async def rotate_node_key(node_id: EntityId, service: ServiceDep):
    """Попередній ключ одразу перестає діяти."""
    return await service.rotate_key(node_id)
