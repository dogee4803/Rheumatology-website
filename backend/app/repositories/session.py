from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session import UserSession
from app.models.user import User


class SessionRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: UUID,
        token_hash: bytes,
        expires_at: datetime,
    ) -> UserSession:
        user_session = UserSession(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        self.session.add(user_session)

        await self.session.flush()

        return user_session

    async def get_authenticated_user(
        self,
        token_hash: bytes,
    ) -> User | None:
        statement = (
            select(User)
            .join(
                UserSession,
                UserSession.user_id == User.id,
            )
            .where(
                UserSession.token_hash == token_hash,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > func.now(),
                User.is_active.is_(True),
            )
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def revoke(self, token_hash: bytes) -> None:
        statement = (
            update(UserSession)
            .where(
                UserSession.token_hash == token_hash,
                UserSession.revoked_at.is_(None),
            )
            .values(revoked_at=func.now())
        )

        await self.session.execute(statement)
