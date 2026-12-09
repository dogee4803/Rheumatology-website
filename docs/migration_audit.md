# Протокол сверки миграции с разделом 2 Дополнения №1

**Дата:** 2026-12-09
**Проверяющий:** Гришаев И.М. гр. 254-321 (аналитик / тестировщик)
**Проверяемый артефакт:** `backend/alembic/versions/b2bd3cd6fe05_initial_schema.py`
**Источник требований:** ТЗ, раздел 2
**Статус:** предварительный (по результатам code review; требуется прогон `tests/test_schema_compliance.py` на живой БД)

---

## 1. Сводка

| Категория | Всего проверено | Соответствует | Расхождений |
|---|---|---|---|
| Enum-типы | 8 | 0 | 8 |
| Таблицы | 16 | 16 (все присутствуют) | — |
| Типы ID (bigserial vs integer) | 8 | 0 | 8 |
| Типы времени (timestamptz) | 16 | 0 | 16 |
| NOT NULL / DEFAULT | по таблицам | частично | есть |
| UNIQUE-ограничения | 7 | 7 | 0 |
| CHECK-ограничения | 4 | 4 | 0 |
| Индексы | 5 | 4 | 1 (DESC) |

**Общий вывод:** структура таблиц и колонок воспроизведена верно, но есть системные расхождения в именах enum, типах `id` и `timestamptz`, а также отсутствует `DESC` в одном индексе. Перечисленные ниже пункты блокируют приёмку по критерию «Инженерное качество» и «Соответствие медицинскому ТЗ».

---

## 2. Детальный протокол расхождений

### 2.1. Enum-типы: имена не совпадают с ТЗ

| Требование ТЗ (раздел 2.1) | Факт в миграции | Статус | Рекомендация |
|---|---|---|---|
| `user_role` | `userrole` (или аналог) | ❌ | Переименовать в `user_role` |
| `sex` | `sex` | ✅ | — |
| `session_status` | `sessionstatus` | ❌ | Переименовать в `session_status` |
| `screening_level` | `screeninglevel` | ❌ | Переименовать в `screening_level` |
| `intake_status` | `intakestatus` | ❌ | Переименовать в `intake_status` |
| `data_source` | `datasource` | ❌ | Переименовать в `data_source` |
| `review_status` | `reviewstatus` | ❌ | Переименовать в `review_status` |
| `reminder_type` | `remindertype` | ❌ | Переименовать в `reminder_type` |
| `audit_action` | `auditaction` | ❌ | Переименовать в `audit_action` |

> Примечание: если в миграции enum создаются через `sa.Enum(..., name="...")`, имя в БД берётся из этого параметра. Проверить через `SELECT typname FROM pg_type WHERE typtype = 'e';`.

### 2.2. Типы ID: `bigserial` заменён на `Integer`

| Таблица | ТЗ | Факт в миграции | Статус |
|---|---|---|---|
| `screening_answers` | `bigserial` | `sa.Integer` | ❌ |
| `symptom_entries` | `bigserial` | `sa.Integer` | ❌ |
| `medications` | `bigserial` | `sa.Integer` | ❌ |
| `medication_intake_log` | `bigserial` | `sa.Integer` | ❌ |
| `lab_results` | `bigserial` | `sa.Integer` | ❌ |
| `visits` | `bigserial` | `sa.Integer` | ❌ |
| `reminders` | `bigserial` | `sa.Integer` | ❌ |
| `knowledge_articles` | `bigserial` | `sa.Integer` | ❌ |

**Рекомендация:** заменить на `sa.BigInteger, autoincrement=True` (или `sa.BigInteger, primary_key=True, autoincrement=True` для PK). Для PostgreSQL можно использовать `sa.BigInteger, primary_key=True` с `server_default=sa.text("nextval(...)")`, но проще `sa.BigInteger, primary_key=True, autoincrement=True` — Alembic сгенерирует `BIGSERIAL`.

### 2.3. Типы времени: `timestamptz` заменён на `timestamp`

| Таблица | ТЗ | Факт в миграции | Статус |
|---|---|---|---|
| `users.created_at`, `updated_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `patient_profiles.updated_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `screening_sessions.started_at`, `completed_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `screening_answers.created_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `screening_results.created_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `symptom_entries.created_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `medications.created_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `medication_intake_log.scheduled_date` (date — ок), `taken_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `lab_results.created_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `visits.created_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `reminders.scheduled_at`, `sent_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `report_exports.generated_at`, `expires_at`, `downloaded_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `knowledge_articles.published_at`, `updated_at` | `timestamptz` | `sa.DateTime()` | ❌ |
| `access_audit.created_at` | `timestamptz` | `sa.DateTime()` | ❌ |

**Рекомендация:** заменить все `sa.DateTime()` на `sa.DateTime(timezone=True)`.

### 2.4. Индексы

| Индекс | Требование ТЗ | Факт в миграции | Статус |
|---|---|---|---|
| `symptom_entries(user_id, entry_date DESC)` | `entry_date DESC` | `entry_date` (ASC) | ❌ |
| `medication_intake_log(user_id, scheduled_date)` | есть | есть | ✅ |
| `screening_sessions(session_token)` | есть | есть | ✅ |
| `lab_results(user_id, lab_date)` | есть | есть | ✅ |
| `access_audit(patient_id, created_at)` | есть | есть | ✅ |

**Рекомендация:** в `create_index` для `symptom_entries` указать `sa.text("entry_date DESC")` или `postgresql_ops`.

### 2.5. NOT NULL / DEFAULT

| Поле | Требование ТЗ | Факт в миграции | Статус |
|---|---|---|---|
| `reminders.status` | `text NOT NULL DEFAULT 'pending'` | `nullable=False`, без `server_default` | ❌ |
| `screening_results.red_flag_codes` | `text[] NOT NULL DEFAULT '{}'` | `nullable=False`, без `server_default` | ❌ |
| `screening_answers.weighted_score` | `NOT NULL` | `nullable=False` | ✅ |
| `users.consent_version` | `NOT NULL` | `nullable=False` | ✅ |
| `users.consent_accepted_at` | `timestamptz` (nullable) | `nullable=True` | ✅ |

**Рекомендация:** добавить `server_default=sa.text("'pending'")` для `reminders.status` и `server_default=sa.text("'{}'")` для `screening_results.red_flag_codes`.

### 2.6. UNIQUE-ограничения (соответствуют)

| Ограничение | Статус |
|---|---|
| `users.email_hash` UNIQUE | ✅ |
| `screening_sessions.session_token` UNIQUE | ✅ |
| `screening_answers(session_id, question_code)` UNIQUE | ✅ |
| `screening_results.session_id` UNIQUE | ✅ |
| `symptom_entries(user_id, entry_date)` UNIQUE | ✅ |
| `medication_intake_log(medication_id, scheduled_date)` UNIQUE | ✅ |
| `knowledge_articles.slug` UNIQUE | ✅ |

### 2.7. CHECK-ограничения (соответствуют)

| Ограничение | Статус |
|---|---|
| `patient_profiles.year_of_birth BETWEEN 1920 AND 2025` | ✅ |
| `symptom_entries.pain_vas BETWEEN 0 AND 10` | ✅ |
| `symptom_entries.morning_stiffness_min BETWEEN 0 AND 1440` | ✅ |
| `symptom_entries.swollen_joints_selfreport >= 0` | ✅ |
| `symptom_entries.painful_joints_selfreport >= 0` | ✅ |
| `symptom_entries.fatigue_vas BETWEEN 0 AND 10` | ✅ |

---

## 3. Требуемые правки (для тимлида / бэкенда)

1. Переименовать все enum-типы в snake_case согласно ТЗ (раздел 2.1).
2. Заменить `sa.Integer` на `sa.BigInteger, autoincrement=True` для всех `bigserial`-полей (раздел 2.2).
3. Заменить `sa.DateTime()` на `sa.DateTime(timezone=True)` во всех `timestamptz`-полях (раздел 2.3).
4. Исправить индекс `symptom_entries`: добавить `DESC` (раздел 2.4).
5. Добавить `server_default` для `reminders.status` и `screening_results.red_flag_codes` (раздел 2.5).

После правок — прогнать `pytest tests/test_schema_compliance.py` и приложить вывод к спринт-отчёту.

---

## 4. Приложение: как воспроизвести проверку

```bash
# 1. Применить миграции на чистую БД
cd backend
alembic upgrade head

# 2. Прогнать автоматический тест соответствия
pytest tests/test_schema_compliance.py -v

# 3. Ручная проверка enum-типов (PostgreSQL)
psql -d rheuma -c "SELECT typname FROM pg_type WHERE typtype = 'e' ORDER BY typname;"

# 4. Ручная проверка индексов
psql -d rheuma -c "\di+ ix_symptom_entries_user_id_entry_date"