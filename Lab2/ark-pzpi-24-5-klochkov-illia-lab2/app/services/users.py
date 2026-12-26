import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, InvalidDataError, NotFoundError
from app.core.security import hash_password, verify_password
from app.models.user import Role, User
from app.repositories.journal import JournalRepository
from app.repositories.user import UserRepository
from app.schemas.common import PageParams
from app.schemas.journal import JournalEntryRead
from app.schemas.user import ProfileUpdate, UserCreate, UserExport, UserRead, UserUpdate
from app.services.integrity import translate_conflicts


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.journal = JournalRepository(session)

    async def list_users(self, page: PageParams, viewer: User) -> tuple[list[User], int]:
        return await self.users.list_sorted(page, viewer.locale)

    async def create(self, data: UserCreate) -> User:
        fields = data.model_dump(exclude={"password"})
        password_hash = await asyncio.to_thread(hash_password, data.password)
        with translate_conflicts():
            user = await self.users.add(User(**fields, password_hash=password_hash))
        await self.session.commit()
        return user

    async def update(self, user_id: int, data: UserUpdate) -> User:
        user = await self._get(user_id)
        changes = data.changes()
        stays_admin = changes.get("role", user.role) == Role.ADMIN
        stays_active = changes.get("is_active", user.is_active)
        if not (stays_admin and stays_active):
            await self._ensure_not_last_admin(user)
        return await self._apply(user, changes)

    async def update_profile(self, user: User, data: ProfileUpdate) -> User:
        changes = data.changes()
        current_password = changes.pop("current_password", None)
        if "password" in changes:
            await self._check_current_password(user, current_password)
        return await self._apply(user, changes)

    async def delete(self, user_id: int) -> None:
        await self.delete_account(await self._get(user_id))

    async def delete_account(self, user: User) -> None:
        """Записи журналу лишаються: БД обнуляє в них user_id."""
        await self._ensure_not_last_admin(user)
        await self.users.delete(user)
        await self.session.commit()

    async def export(self, user: User) -> UserExport:
        entries = await self.journal.list_for_user(user.id)
        return UserExport(
            user=UserRead.model_validate(user),
            journal_entries=[JournalEntryRead.model_validate(entry) for entry in entries],
        )

    async def _get(self, user_id: int) -> User:
        user = await self.users.get(user_id)
        if user is None:
            raise NotFoundError("user_not_found", "Користувача не знайдено")
        return user

    async def _apply(self, user: User, changes: dict) -> User:
        if "password" in changes:
            password = changes.pop("password")
            changes["password_hash"] = await asyncio.to_thread(hash_password, password)
        for field, value in changes.items():
            setattr(user, field, value)
        with translate_conflicts():
            await self.users.flush()
        await self.session.commit()
        return user

    async def _check_current_password(self, user: User, password: str) -> None:
        if not await asyncio.to_thread(verify_password, password, user.password_hash):
            raise InvalidDataError("wrong_password", "Поточний пароль неправильний")

    async def _ensure_not_last_admin(self, user: User) -> None:
        if await self.users.lock_active_admin_ids() == [user.id]:
            raise ConflictError("last_admin", "Потрібен щонайменше один активний адміністратор")
