from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import UserRole
from app.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_email_hash(
        self,
        email_hash: bytes,
    ) -> User | None:
        statement = select(User).where(User.email_hash == email_hash)

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def create(
        self,
        email_hash: bytes,
        password_hash: str,
    ) -> User:
        user = User(
            email_hash=email_hash,
            password_hash=password_hash,
            role=UserRole.patient,
        )

        self.session.add(user)

        await self.session.flush()
        await self.session.refresh(user)

        return user
