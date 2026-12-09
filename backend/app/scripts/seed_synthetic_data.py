"""
Seed-скрипт синтетических данных для демо и тестирования.

Требования:
    - Использовать ТОЛЬКО синтетические данные (ТЗ раздел 6, Дополнение №1 раздел 5.2).
    - Не использовать реальные персональные данные.
    - Заполнить все таблицы раздела 2 Дополнения №1.

Запуск:
    cd backend
    python -m app.scripts.seed_synthetic_data

Переменные окружения:
    DATABASE_URL — строка подключения (по умолчанию PostgreSQL localhost)
    APP_HMAC_KEY — ключ для HMAC-хеша email (для генерации email_hash)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import random
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Импорт моделей — подставьте актуальные пути из проекта
# from app.models import (
#     User, PatientProfile, ScreeningSession, ScreeningAnswer, ScreeningResult,
#     SymptomEntry, Medication, MedicationIntakeLog, LabResult, Visit,
#     Reminder, ReportExport, KnowledgeArticle, AccessAudit,
# )

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/rheuma",
)
APP_HMAC_KEY = os.environ.get("APP_HMAC_KEY", "dev-only-key-change-me")

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, future=True)


# ---------------------------------------------------------------------------
# Утилиты
# ---------------------------------------------------------------------------

def hmac_email(email: str) -> bytes:
    """HMAC-SHA256(email, ключ) — как требует раздел 1 Дополнения."""
    return hmac.new(
        APP_HMAC_KEY.encode("utf-8"),
        email.lower().strip().encode("utf-8"),
        hashlib.sha256,
    ).digest()


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def random_past_datetime(days_back: int = 90) -> datetime:
    return now_utc() - timedelta(
        days=random.randint(0, days_back),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59),
    )


# ---------------------------------------------------------------------------
# Генераторы строк
# ---------------------------------------------------------------------------

FIRST_NAMES = ["Анна", "Иван", "Мария", "Пётр", "Ольга", "Сергей", "Елена", "Дмитрий"]
LAST_NAMES = ["Иванова", "Петров", "Сидорова", "Кузнецов", "Смирнова", "Попов"]
DIAGNOSIS_CODES = [None, "M05", "M10", "M32", "M45"]  # РА, подагра, СКВ, СпА

MEDICATIONS = [
    ("Метотрексат", "10 мг", {"days": [1], "times": ["08:00"]}),
    ("Фолиевая кислота", "5 мг", {"days": [2, 4, 6], "times": ["08:00"]}),
    ("Ибупрофен", "400 мг", {"days": [1, 2, 3, 4, 5, 6, 7], "times": ["08:00", "20:00"]}),
    ("Гидроксихлорохин", "200 мг", {"days": [1, 2, 3, 4, 5, 6, 7], "times": ["08:00"]}),
]

LAB_TESTS = [
    ("CRP", "mg/L", (0, 30), (0, 5)),
    ("ESR", "mm/h", (2, 60), (0, 15)),
    ("RF", "IU/mL", (0, 100), (0, 14)),
    ("ACPA", "U/mL", (0, 200), (0, 20)),
    ("ANA", "titer", (0, 640), (0, 160)),
]


# ---------------------------------------------------------------------------
# Заполнение
# ---------------------------------------------------------------------------

def seed_users(session: Session, count: int = 5) -> list:
    """Создать пользователей с HMAC-хешем email."""
    users = []
    for i in range(count):
        email = f"patient{i+1}@example.test"
        user = User(
            id=uuid.uuid4(),
            email_hash=hmac_email(email),
            password_hash="$argon2id$v=19$m=65536,t=3,p=4$placeholder",  # заглушка
            role="patient",
            consent_version="v1.0",
            consent_accepted_at=now_utc() - timedelta(days=random.randint(1, 60)),
            created_at=now_utc() - timedelta(days=random.randint(1, 60)),
            updated_at=now_utc(),
        )
        session.add(user)
        users.append(user)
    session.flush()
    print(f"[seed] users: {len(users)}")
    return users


def seed_patient_profiles(session: Session, users: list) -> None:
    """Профили: только год рождения, без даты."""
    for user in users:
        profile = PatientProfile(
            user_id=user.id,
            year_of_birth=random.randint(1950, 2000),
            sex=random.choice(["male", "female", "undisclosed"]),
            diagnosis_code=random.choice(DIAGNOSIS_CODES),
            diagnosis_confirmed_by_doctor=random.choice([True, False]),
            updated_at=now_utc(),
        )
        session.add(profile)
    session.flush()
    print(f"[seed] patient_profiles: {len(users)}")


def seed_screening_sessions(session: Session, users: list) -> list:
    """Сессии анкеты: часть — гостевые (user_id=NULL), часть — привязаны к пользователю."""
    sessions = []
    # 3 гостевых
    for _ in range(3):
        s = ScreeningSession(
            id=uuid.uuid4(),
            session_token=uuid.uuid4(),
            user_id=None,
            status="in_progress",
            started_at=random_past_datetime(30),
            completed_at=None,
        )
        session.add(s)
        sessions.append(s)
    # 5 привязанных к пользователям
    for user in users:
        s = ScreeningSession(
            id=uuid.uuid4(),
            session_token=uuid.uuid4(),
            user_id=user.id,
            status="completed",
            started_at=random_past_datetime(30),
            completed_at=now_utc() - timedelta(days=random.randint(0, 5)),
        )
        session.add(s)
        sessions.append(s)
    session.flush()
    print(f"[seed] screening_sessions: {len(sessions)}")
    return sessions


def seed_screening_answers_and_results(session: Session, sessions: list) -> None:
    """Ответы и результаты с разными уровнями настороженности."""
    levels = ["low", "medium", "high", "red_flag"]
    for idx, s in enumerate(sessions):
        level = levels[idx % len(levels)]
        # 3 ответа на сессию (для демо достаточно)
        for code, score in [("A1", 1), ("A6", 1), ("Г1", 1)]:
            session.add(
                ScreeningAnswer(
                    session_id=s.id,
                    question_code=code,
                    value=json.dumps({"yes": True}),
                    weighted_score=score,
                    created_at=now_utc(),
                )
            )
        # Результат
        if level == "low":
            block_scores = {"A": 1, "Б": 1, "Г": 1}
            total = 3
            red_flags: list[str] = []
        elif level == "medium":
            block_scores = {"A": 3, "Б": 2, "Г": 2}
            total = 7
            red_flags = []
        elif level == "high":
            block_scores = {"A": 5, "Б": 4, "Г": 3}
            total = 12
            red_flags = []
        else:  # red_flag
            block_scores = {"A": 2, "Б": 1, "Г": 1}
            total = 4
            red_flags = ["В2"]

        session.add(
            ScreeningResult(
                id=uuid.uuid4(),
                session_id=s.id,
                block_scores=json.dumps(block_scores, ensure_ascii=False),
                total_score=total,
                red_flag_codes=red_flags,
                level=level,
                weights_version="draft-v1",
                created_at=now_utc(),
            )
        )
    session.flush()
    print(f"[seed] screening_answers + screening_results: {len(sessions)}")


def seed_symptom_entries(session: Session, users: list) -> None:
    """Дневник симптомов: соблюдаем CHECK-ограничения."""
    count = 0
    for user in users:
        for days_ago in range(0, 14, 2):  # 7 записей на пользователя
            session.add(
                SymptomEntry(
                    user_id=user.id,
                    entry_date=date.today() - timedelta(days=days_ago),
                    pain_vas=random.randint(0, 10),
                    morning_stiffness_min=random.choice([0, 15, 30, 45, 60, 90, 120]),
                    swollen_joints_selfreport=random.randint(0, 10),
                    painful_joints_selfreport=random.randint(0, 20),
                    fatigue_vas=random.randint(0, 10),
                    flares=random.choice([True, False]),
                    notes_enc=None,  # шифрование на уровне приложения — здесь NULL
                    created_at=now_utc() - timedelta(days=days_ago),
                )
            )
            count += 1
    session.flush()
    print(f"[seed] symptom_entries: {count}")


def seed_medications_and_intake(session: Session, users: list) -> None:
    """Препараты и журнал приёма."""
    med_count = 0
    log_count = 0
    for user in users:
        for name, dose, schedule in MEDICATIONS[:2]:  # по 2 препарата на пользователя
            med = Medication(
                user_id=user.id,
                name=name,
                dose=dose,
                schedule=json.dumps(schedule, ensure_ascii=False),
                start_date=date.today() - timedelta(days=30),
                end_date=None,
                is_active=True,
                created_at=now_utc() - timedelta(days=30),
            )
            session.add(med)
            session.flush()
            med_count += 1

            # Журнал приёма за 7 дней
            for days_ago in range(0, 7):
                scheduled = date.today() - timedelta(days=days_ago)
                status = random.choice(["taken", "taken", "taken", "skipped", "delayed"])
                taken_at = None
                if status == "taken":
                    taken_at = now_utc() - timedelta(days=days_ago, hours=random.randint(0, 6))
                session.add(
                    MedicationIntakeLog(
                        medication_id=med.id,
                        user_id=user.id,
                        scheduled_date=scheduled,
                        taken_at=taken_at,
                        status=status,
                        reason_skipped=("forgot" if status == "skipped" else None),
                    )
                )
                log_count += 1
    session.flush()
    print(f"[seed] medications: {med_count}, medication_intake_log: {log_count}")


def seed_lab_results(session: Session, users: list) -> None:
    """Лабораторные результаты."""
    count = 0
    for user in users:
        for code, unit, value_range, ref_range in LAB_TESTS:
            session.add(
                LabResult(
                    user_id=user.id,
                    test_code=code,
                    value=round(random.uniform(*value_range), 2),
                    unit=unit,
                    lab_date=date.today() - timedelta(days=random.randint(1, 60)),
                    reference_range=json.dumps(
                        {"min": ref_range[0], "max": ref_range[1]}, ensure_ascii=False
                    ),
                    entered_by=random.choice(["patient", "doctor"]),
                    created_at=now_utc() - timedelta(days=random.randint(1, 60)),
                )
            )
            count += 1
    session.flush()
    print(f"[seed] lab_results: {count}")


def seed_visits(session: Session, users: list) -> None:
    """Визиты к врачу."""
    count = 0
    for user in users:
        for _ in range(2):
            session.add(
                Visit(
                    user_id=user.id,
                    visit_date=date.today() - timedelta(days=random.randint(1, 90)),
                    doctor_specialty=random.choice(["терапевт", "ревматолог"]),
                    notes_enc=None,
                    next_visit_date=date.today() + timedelta(days=random.randint(7, 90)),
                    created_at=now_utc() - timedelta(days=random.randint(1, 90)),
                )
            )
            count += 1
    session.flush()
    print(f"[seed] visits: {count}")


def seed_reminders(session: Session, users: list) -> None:
    """Напоминания (внутренние, без push/email)."""
    count = 0
    for user in users:
        for rtype in ["medication", "visit", "lab"]:
            session.add(
                Reminder(
                    user_id=user.id,
                    type=rtype,
                    related_id=None,
                    scheduled_at=now_utc() + timedelta(days=random.randint(1, 14)),
                    sent_at=None,
                    status="pending",
                )
            )
            count += 1
    session.flush()
    print(f"[seed] reminders: {count}")


def seed_report_exports(session: Session, users: list) -> None:
    """Экспорты отчётов для врача."""
    count = 0
    for user in users:
        generated_at = now_utc() - timedelta(days=random.randint(0, 5))
        session.add(
            ReportExport(
                id=uuid.uuid4(),
                user_id=user.id,
                period_start=date.today() - timedelta(days=30),
                period_end=date.today(),
                generated_at=generated_at,
                file_ref=f"synthetic/report_{user.id}.pdf",
                expires_at=generated_at + timedelta(hours=24),
                downloaded_at=None,
            )
        )
        count += 1
    session.flush()
    print(f"[seed] report_exports: {count}")


def seed_knowledge_articles(session: Session, users: list) -> None:
    """Черновики статей библиотеки знаний (4 нозологии)."""
    author = users[0]
    articles = [
        ("ra", "RA", "Ревматоидный артрит (РА)"),
        ("gout", "GOUT", "Подагра"),
        ("sle", "SLE", "Системная красная волчанка (СКВ)"),
        ("spa", "SPA", "Спондилоартрит (СпА)"),
    ]
    for slug, tag, title in articles:
        session.add(
            KnowledgeArticle(
                slug=slug,
                disease_tag=tag,
                title=title,
                body=f"# {title}\n\nЧерновик. Ожидает рецензии куратора.",
                status="draft",
                author_id=author.id,
                reviewer_id=None,
                version=1,
                published_at=None,
                updated_at=now_utc(),
            )
        )
    session.flush()
    print(f"[seed] knowledge_articles: {len(articles)}")


def seed_access_audit(session: Session, users: list) -> None:
    """Записи аудита доступа (для демо)."""
    count = 0
    for user in users:
        for action in ["read", "create", "export"]:
            session.add(
                AccessAudit(
                    actor_user_id=user.id,
                    patient_id=user.id,
                    action=action,
                    object_type="symptom_entries",
                    object_id=str(random.randint(1, 100)),
                    created_at=now_utc() - timedelta(days=random.randint(0, 10)),
                )
            )
            count += 1
    session.flush()
    print(f"[seed] access_audit: {count}")


# ---------------------------------------------------------------------------
# Точка входа
# ---------------------------------------------------------------------------

def main() -> None:
    random.seed(42)  # воспроизводимость
    with SessionLocal() as session:
        try:
            users = seed_users(session)
            seed_patient_profiles(session, users)
            sessions = seed_screening_sessions(session, users)
            seed_screening_answers_and_results(session, sessions)
            seed_symptom_entries(session, users)
            seed_medications_and_intake(session, users)
            seed_lab_results(session, users)
            seed_visits(session, users)
            seed_reminders(session, users)
            seed_report_exports(session, users)
            seed_knowledge_articles(session, users)
            seed_access_audit(session, users)
            session.commit()
            print("\n[seed] Готово. Синтетические данные загружены.")
            print("[seed] ВАЖНО: данные только для демо/тестов, не для реальных пациентов.")
        except Exception:
            session.rollback()
            raise


if __name__ == "__main__":
    main()