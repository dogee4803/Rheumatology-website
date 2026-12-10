import asyncio

from sqlalchemy.dialects.postgresql import insert

from app.db.database import AsyncSessionLocal
from app.models.consent import ConsentDocument
from app.models.enums import ConsentType

DOCUMENTS = [
    {
        "type": ConsentType.user_agreement,
        "version": "0.1-dev",
        "content": (
            "Тестовое пользовательское соглашение. "
            "Система предназначена для использования "
            "в рамках учебного стенда."
        ),
        "is_active": True,
    },
    {
        "type": ConsentType.personal_data_consent,
        "version": "0.1-dev",
        "content": (
            "Тестовое согласие для учебного стенда. "
            "Допускается использование только "
            "синтетических данных и вымышленных профилей."
        ),
        "is_active": True,
    },
    {
        "type": ConsentType.medical_disclaimer,
        "version": "1.0",
        "content": (
            "Это автоматический анализ снимков. "
            "Результат не является диагностикой "
            "или медицинской рекомендацией. "
            "Интерпретацию исследования обсудите с врачом"
        ),
        "is_active": True,
    },
]


async def seed_consents() -> None:
    async with AsyncSessionLocal() as session:
        for document in DOCUMENTS:
            statement = (
                insert(ConsentDocument).values(**document).on_conflict_do_nothing()
            )

            await session.execute(statement)

        await session.commit()

    print("Consent documents seed completed")


if __name__ == "__main__":
    asyncio.run(seed_consents())
