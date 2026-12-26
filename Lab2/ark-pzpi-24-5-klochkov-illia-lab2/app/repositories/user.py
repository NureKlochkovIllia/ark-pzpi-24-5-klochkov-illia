from sqlalchemy import select

from app.models.user import Locale, Role, User
from app.repositories.base import ICU_COLLATIONS, BaseRepository
from app.schemas.common import PageParams


class UserRepository(BaseRepository[User]):
    model = User

    async def find_by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(User.email == email))

    async def list_sorted(self, page: PageParams, locale: Locale) -> tuple[list[User], int]:
        name = User.full_name.collate(ICU_COLLATIONS[locale])
        return await self.paginate(select(User).order_by(name, User.id), page)

    async def lock_active_admin_ids(self) -> list[int]:
        """Блокує адміністраторів, щоб два паралельні запити не прибрали останніх двох."""
        statement = (
            select(User.id)
            .where(User.role == Role.ADMIN, User.is_active)
            .order_by(User.id)
            .with_for_update()
        )
        return list(await self.session.scalars(statement))
