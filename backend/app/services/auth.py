from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.security import hash_email, hash_password
from app.models.user import User
from app.repositories.user import UserRepository


class UserAlreadyExistsError(Exception):
    """Raised when a user with this email already exists."""


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = UserRepository(session)

    async def register(
        self,
        email: str,
        password: str,
    ) -> User:
        email_hash = hash_email(email)

        existing_user = await self.repository.get_by_email_hash(email_hash)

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
            existing_user = await self.repository.get_by_email_hash(email_hash)

            if existing_user is not None:
                raise UserAlreadyExistsError from None

            raise

        return user
