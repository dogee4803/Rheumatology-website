from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.models.enums import ConsentType
from app.schemas.consent import (
    ConsentDocumentResponse,
    ConsentStatusResponse,
)
from app.services.consent import ConsentService


def make_status(
    consent_type: ConsentType,
    accepted: bool,
) -> ConsentStatusResponse:
    return ConsentStatusResponse(
        document=ConsentDocumentResponse(
            id=uuid4(),
            type=consent_type,
            version="1.0",
            content="Test document",
        ),
        accepted=accepted,
    )


@pytest.mark.asyncio
async def test_all_required_consents_accepted():
    service = ConsentService(AsyncMock())

    service.get_status = AsyncMock(
        return_value=[
            make_status(consent_type, True)
            for consent_type in ConsentType
        ]
    )

    assert await service.has_required_consents(uuid4())


@pytest.mark.asyncio
async def test_missing_required_consent():
    service = ConsentService(AsyncMock())

    service.get_status = AsyncMock(
        return_value=[
            make_status(ConsentType.user_agreement, True),
            make_status(ConsentType.personal_data_consent, False),
            make_status(ConsentType.medical_disclaimer, True),
        ]
    )

    assert not await service.has_required_consents(uuid4())


@pytest.mark.asyncio
async def test_missing_required_document():
    service = ConsentService(AsyncMock())

    service.get_status = AsyncMock(
        return_value=[
            make_status(ConsentType.user_agreement, True),
            make_status(ConsentType.medical_disclaimer, True),
        ]
    )

    assert not await service.has_required_consents(uuid4())


@pytest.mark.asyncio
async def test_empty_consent_documents():
    service = ConsentService(AsyncMock())

    service.get_status = AsyncMock(return_value=[])

    assert not await service.has_required_consents(uuid4())
