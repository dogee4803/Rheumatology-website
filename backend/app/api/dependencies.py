from typing import Annotated

from app.core.config import settings
from app.core.security import hash_session_token
from app.db.database import get_db
from app.models.user import User
from app.repositories.session import SessionRepository
from app.services.consent import ConsentService
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession


async def get_current_user(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
    )

    if not token or len(token) != 43:
        raise unauthorized

    repository = SessionRepository(session)

    user = await repository.get_authenticated_user(hash_session_token(token))

    if user is None:
        raise unauthorized

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

async def require_consents(
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    service = ConsentService(session)

    if not await service.has_required_consents(
        current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Required consents have not been accepted",
        )

    return current_user


ConsentedUser = Annotated[
    User,
    Depends(require_consents),
]
