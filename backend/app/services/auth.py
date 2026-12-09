from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.security import (
    generate_session_token,
    hash_email,
    hash_password,
    hash_session_token,
    needs_password_rehash,
    verify_password,
)
from app.models.user import User
from app.repositories.session import SessionRepository
from app.repositories.user import UserRepository
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool


class UserAlreadyExistsError(Exception):
    """Raised when a user with this email already exists."""


class InvalidCredentialsError(Exception):
    """Raised when authentication fails."""


DUMMY_PASSWORD_HASH = hash_password(
    generate_session_token()
)


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = UserRepository(session)
        self.session_repository = SessionRepository(session)

    async def register(
        self,
        email: str,
        password: str,
    ) -> User:
        email_hash = hash_email(email)

        existing_user = await self.repository.get_by_email_hash(
            email_hash
        )

        if existing_user is not None:
            raise UserAlreadyExistsError

        password_hash = await run_in_threadpool(
            hash_password,
            password,
        )

        try:
            async with self.session.begin_nested():
                user = await self.repository.create(
                    email_hash=email_hash,
                    password_hash=password_hash,
                )
        except IntegrityError:
            existing_user = await self.repository.get_by_email_hash(
                email_hash
            )

            if existing_user is not None:
                raise UserAlreadyExistsError from None

            raise

        return user

    async def login(
        self,
        email: str,
        password: str,
    ) -> tuple[User, str]:
        email_hash = hash_email(email)

        user = await self.repository.get_by_email_hash(
            email_hash
        )

        stored_hash = (
            user.password_hash
            if user is not None
            else DUMMY_PASSWORD_HASH
        )

        password_valid = await run_in_threadpool(
            verify_password,
            password,
            stored_hash,
        )

        if (
            user is None
            or not password_valid
            or not user.is_active
        ):
            raise InvalidCredentialsError

        if needs_password_rehash(user.password_hash):
            user.password_hash = await run_in_threadpool(
                hash_password,
                password,
            )

        token = generate_session_token()

        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=settings.SESSION_TTL_SECONDS
        )

        await self.session_repository.create(
            user_id=user.id,
            token_hash=hash_session_token(token),
            expires_at=expires_at,
        )

        return user, token

    async def logout(self, token: str) -> None:
        await self.session_repository.revoke(
            hash_session_token(token)
        )
