from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.db.database import get_db
from app.schemas.consent import (
    AcceptConsentRequest,
    ConsentDocumentResponse,
    ConsentStatusResponse,
    RevokeConsentRequest,
    UserConsentResponse,
)
from app.services.consent import (
    ConsentDocumentNotFoundError,
    ConsentService,
)


router = APIRouter(
    prefix="/consents",
    tags=["Consents"],
)


@router.get(
    "/documents",
    response_model=list[ConsentDocumentResponse],
)
async def get_documents(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[ConsentDocumentResponse]:
    service = ConsentService(session)

    documents = await service.get_documents()

    return [
        ConsentDocumentResponse.model_validate(document)
        for document in documents
    ]


@router.get(
    "/status",
    response_model=list[ConsentStatusResponse],
)
async def get_consent_status(
    current_user: CurrentUser,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[ConsentStatusResponse]:
    service = ConsentService(session)

    response.headers["Cache-Control"] = "no-store"

    return await service.get_status(current_user.id)


@router.post(
    "/accept",
    response_model=UserConsentResponse,
)
async def accept_consent(
    data: AcceptConsentRequest,
    current_user: CurrentUser,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> UserConsentResponse:
    service = ConsentService(session)

    try:
        consent = await service.accept(
            user_id=current_user.id,
            document_id=data.document_id,
        )
    except ConsentDocumentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active consent document not found",
        ) from None

    result = UserConsentResponse.model_validate(consent)

    await session.commit()

    response.headers["Cache-Control"] = "no-store"

    return result


@router.post(
    "/revoke",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def revoke_consent(
    data: RevokeConsentRequest,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    service = ConsentService(session)

    await service.revoke(
        user_id=current_user.id,
        document_id=data.document_id,
    )

    await session.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT,
        headers={"Cache-Control": "no-store"},
    )
