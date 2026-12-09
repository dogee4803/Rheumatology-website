"""
Автоматическая проверка соответствия схемы БД разделу 2 Дополнения №1.

Запуск:
    pytest tests/test_schema_compliance.py -v

Требования:
    - применённые миграции (alembic upgrade head)
    - переменные окружения для подключения к БД (DATABASE_URL)
"""

import os

import pytest
from sqlalchemy import create_engine, inspect, text


DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/rheuma_test",
)


@pytest.fixture(scope="module")
def engine():
    eng = create_engine(DATABASE_URL)
    yield eng
    eng.dispose()


@pytest.fixture(scope="module")
def inspector(engine):
    return inspect(engine)


# ---------------------------------------------------------------------------
# 1. Enum-типы
# ---------------------------------------------------------------------------

EXPECTED_ENUMS = {
    "user_role": {"patient", "admin", "medical_reviewer"},
    "sex": {"male", "female", "undisclosed"},
    "session_status": {"in_progress", "completed", "abandoned"},
    "screening_level": {"low", "medium", "high", "red_flag"},
    "intake_status": {"taken", "skipped", "delayed"},
    "data_source": {"patient", "doctor"},
    "review_status": {"draft", "under_review", "approved", "published"},
    "reminder_type": {"medication", "visit", "lab"},
    "audit_action": {"read", "create", "update", "delete", "export"},
}


@pytest.mark.parametrize("enum_name", sorted(EXPECTED_ENUMS))
def test_enum_exists_with_correct_name(engine, enum_name):
    """Имя enum-типа в БД должно совпадать с ТЗ (snake_case)."""
    with engine.connect() as conn:
        result = conn.execute(
            text("SELECT typname FROM pg_type WHERE typtype = 'e' AND typname = :name"),
            {"name": enum_name},
        ).fetchone()
    assert result is not None, (
        f"Enum-тип '{enum_name}' не найден в БД. "
        f"Проверьте имя в миграции (раздел 2.1 Дополнения)."
    )


@pytest.mark.parametrize("enum_name,expected_values", sorted(EXPECTED_ENUMS.items()))
def test_enum_values(engine, enum_name, expected_values):
    """Набор значений enum должен совпадать с ТЗ."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT e.enumlabel "
                "FROM pg_enum e "
                "JOIN pg_type t ON t.oid = e.enumtypid "
                "WHERE t.typname = :name"
            ),
            {"name": enum_name},
        ).fetchall()
    actual = {r[0] for r in rows}
    assert actual == expected_values, (
        f"Значения enum '{enum_name}' не совпадают. "
        f"Ожидалось: {expected_values}, получено: {actual}"
    )


# ---------------------------------------------------------------------------
# 2. Типы ID: bigserial для перечисленных таблиц
# ---------------------------------------------------------------------------

BIGSERIAL_TABLES = [
    "screening_answers",
    "symptom_entries",
    "medications",
    "medication_intake_log",
    "lab_results",
    "visits",
    "reminders",
    "knowledge_articles",
]


@pytest.mark.parametrize("table_name", BIGSERIAL_TABLES)
def test_id_is_bigint(engine, table_name):
    """Поле id должно быть BIGINT (bigserial), а не INTEGER."""
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT data_type "
                "FROM information_schema.columns "
                "WHERE table_name = :t AND column_name = 'id'"
            ),
            {"t": table_name},
        ).fetchone()
    assert row is not None, f"Таблица '{table_name}' или колонка 'id' не найдена"
    assert row[0].lower() == "bigint", (
        f"В таблице '{table_name}' колонка id имеет тип '{row[0]}', ожидался 'bigint' "
        f"(раздел 2.2 Дополнения)."
    )


# ---------------------------------------------------------------------------
# 3. Типы времени: timestamptz
# ---------------------------------------------------------------------------

TIMESTAMPTZ_COLUMNS = [
    ("users", "created_at"),
    ("users", "updated_at"),
    ("users", "consent_accepted_at"),
    ("patient_profiles", "updated_at"),
    ("screening_sessions", "started_at"),
    ("screening_sessions", "completed_at"),
    ("screening_answers", "created_at"),
    ("screening_results", "created_at"),
    ("symptom_entries", "created_at"),
    ("medications", "created_at"),
    ("medication_intake_log", "taken_at"),
    ("lab_results", "created_at"),
    ("visits", "created_at"),
    ("reminders", "scheduled_at"),
    ("reminders", "sent_at"),
    ("report_exports", "generated_at"),
    ("report_exports", "expires_at"),
    ("report_exports", "downloaded_at"),
    ("knowledge_articles", "published_at"),
    ("knowledge_articles", "updated_at"),
    ("access_audit", "created_at"),
]


@pytest.mark.parametrize("table_name,column_name", TIMESTAMPTZ_COLUMNS)
def test_timestamp_with_timezone(engine, table_name, column_name):
    """Все timestamptz-поля должны иметь timezone=True."""
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT data_type "
                "FROM information_schema.columns "
                "WHERE table_name = :t AND column_name = :c"
            ),
            {"t": table_name, "c": column_name},
        ).fetchone()
    assert row is not None, f"{table_name}.{column_name} не найдено"
    assert row[0].lower() == "timestamp with time zone", (
        f"{table_name}.{column_name} имеет тип '{row[0]}', "
        f"ожидался 'timestamp with time zone' (раздел 2.3 Дополнения)."
    )


# ---------------------------------------------------------------------------
# 4. Индексы
# ---------------------------------------------------------------------------

EXPECTED_INDEXES = [
    ("symptom_entries", ["user_id", "entry_date"]),
    ("medication_intake_log", ["user_id", "scheduled_date"]),
    ("screening_sessions", ["session_token"]),
    ("lab_results", ["user_id", "lab_date"]),
    ("access_audit", ["patient_id", "created_at"]),
]


@pytest.mark.parametrize("table_name,columns", EXPECTED_INDEXES)
def test_index_exists(inspector, table_name, columns):
    """Обязательные индексы из раздела 2.5 должны существовать."""
    indexes = inspector.get_indexes(table_name)
    found = any(idx["column_names"] == columns for idx in indexes)
    assert found, (
        f"Индекс на {table_name}({', '.join(columns)}) не найден. "
        f"Существующие: {[i['column_names'] for i in indexes]}"
    )


def test_symptom_entries_index_has_desc(engine):
    """Индекс symptom_entries(user_id, entry_date DESC) должен содержать DESC."""
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT indexdef FROM pg_indexes "
                "WHERE tablename = 'symptom_entries' "
                "AND indexname LIKE '%entry_date%'"
            )
        ).fetchone()
    assert row is not None, "Индекс на symptom_entries.entry_date не найден"
    assert "DESC" in row[0].upper(), (
        f"Индекс не содержит DESC: {row[0]}. "
        f"Требование раздела 2.5 Дополнения."
    )


# ---------------------------------------------------------------------------
# 5. NOT NULL / DEFAULT
# ---------------------------------------------------------------------------

DEFAULTS = [
    ("reminders", "status", "'pending'"),
    ("screening_results", "red_flag_codes", "'{}'"),
]


@pytest.mark.parametrize("table_name,column_name,expected_default", DEFAULTS)
def test_server_default(engine, table_name, column_name, expected_default):
    """server_default должен быть задан согласно ТЗ."""
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT column_default FROM information_schema.columns "
                "WHERE table_name = :t AND column_name = :c"
            ),
            {"t": table_name, "c": column_name},
        ).fetchone()
    assert row is not None, f"{table_name}.{column_name} не найдено"
    assert row[0] is not None, (
        f"{table_name}.{column_name} не имеет server_default, "
        f"ожидался {expected_default} (раздел 2.5 Дополнения)."
    )
    normalized = row[0].replace("::text", "").replace("::text[]", "")
    assert expected_default.strip("'") in normalized, (
        f"{table_name}.{column_name}: default = {row[0]}, ожидался {expected_default}"
    )


# ---------------------------------------------------------------------------
# 6. CHECK-ограничения
# ---------------------------------------------------------------------------

EXPECTED_CHECKS = [
    ("patient_profiles", "year_of_birth"),
    ("symptom_entries", "pain_vas"),
    ("symptom_entries", "morning_stiffness_min"),
]


@pytest.mark.parametrize("table_name,column_name", EXPECTED_CHECKS)
def test_check_constraint_exists(inspector, table_name, column_name):
    """CHECK-ограничения из ТЗ должны присутствовать."""
    checks = inspector.get_check_constraints(table_name)
    found = any(column_name in (c.get("sqltext") or "") for c in checks)
    assert found, (
        f"CHECK-ограничение на {table_name}.{column_name} не найдено. "
        f"Существующие: {[c.get('sqltext') for c in checks]}"
    )


# ---------------------------------------------------------------------------
# 7. UNIQUE-ограничения
# ---------------------------------------------------------------------------

EXPECTED_UNIQUES = [
    ("users", ["email_hash"]),
    ("screening_sessions", ["session_token"]),
    ("screening_answers", ["session_id", "question_code"]),
    ("screening_results", ["session_id"]),
    ("symptom_entries", ["user_id", "entry_date"]),
    ("medication_intake_log", ["medication_id", "scheduled_date"]),
    ("knowledge_articles", ["slug"]),
]


@pytest.mark.parametrize("table_name,columns", EXPECTED_UNIQUES)
def test_unique_constraint(inspector, table_name, columns):
    """UNIQUE-ограничения из ТЗ должны присутствовать."""
    uniques = inspector.get_unique_constraints(table_name)
    indexes = inspector.get_indexes(table_name)
    found = any(u["column_names"] == columns for u in uniques) or any(
        i["column_names"] == columns and i["unique"] for i in indexes
    )
    assert found, (
        f"UNIQUE на {table_name}({', '.join(columns)}) не найден. "
        f"Constraints: {[u['column_names'] for u in uniques]}, "
        f"indexes: {[(i['column_names'], i['unique']) for i in indexes]}"
    )