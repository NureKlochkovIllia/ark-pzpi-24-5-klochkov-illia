import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AuthenticationError, NotFoundError
from app.core.security import generate_node_key, hash_node_key
from app.models.node import Node
from app.models.user import User
from app.repositories.node import NodeRepository
from app.repositories.room import RoomRepository
from app.schemas.common import PageParams
from app.schemas.node import NodeCreate, NodeRead, NodeUpdate, NodeWithKey
from app.services.integrity import translate_conflicts


class NodeService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.nodes = NodeRepository(session)
        self.rooms = RoomRepository(session)

    async def authenticate(self, key: str) -> Node:
        key_hash = hash_node_key(key)
        node = await self.nodes.find_by_key_hash(key_hash)
        if (
            node is None
            or not secrets.compare_digest(node.api_key_hash, key_hash)
            or not node.is_active
        ):
            raise AuthenticationError("invalid_node_key", "Ключ вузла недійсний")
        return node

    async def list_nodes(self, page: PageParams, viewer: User) -> tuple[list[Node], int]:
        return await self.nodes.list_sorted(page, viewer.locale)

    async def create(self, data: NodeCreate) -> NodeWithKey:
        await self.rooms.require(data.room_id)
        key = generate_node_key()
        with translate_conflicts():
            node = await self.nodes.add(Node(**data.model_dump(), api_key_hash=hash_node_key(key)))
        await self.session.commit()
        return self._with_key(node, key)

    async def update(self, node_id: int, data: NodeUpdate) -> Node:
        node = await self._get(node_id)
        changes = data.changes()
        if "room_id" in changes:
            await self.rooms.require(changes["room_id"])
        for field, value in changes.items():
            setattr(node, field, value)
        with translate_conflicts():
            await self.nodes.flush()
        await self.session.commit()
        return node

    async def rotate_key(self, node_id: int) -> NodeWithKey:
        node = await self._get(node_id)
        key = generate_node_key()
        node.api_key_hash = hash_node_key(key)
        await self.session.commit()
        return self._with_key(node, key)

    async def delete(self, node_id: int) -> None:
        node = await self._get(node_id)
        with translate_conflicts():
            await self.nodes.delete(node)
        await self.session.commit()

    async def _get(self, node_id: int) -> Node:
        node = await self.nodes.get(node_id)
        if node is None:
            raise NotFoundError("node_not_found", "Вузол не знайдено")
        return node

    def _with_key(self, node: Node, key: str) -> NodeWithKey:
        public_fields = NodeRead.model_validate(node).model_dump()
        return NodeWithKey(**public_fields, api_key=key)
