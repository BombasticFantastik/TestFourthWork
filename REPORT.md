# Отчёт по тестированию Subscription Manager API

Дата: 2026-12-11  
Проект: `backend/` — FastAPI-сервис управления подписками  
Стек: Python 3.11, FastAPI 0.167.0, Pydantic 2.14.4, pytest 9.2.0, bcrypt 4.0.1, PyJWT 2.15.1

## 1. Исходные файлы

| Файл | Назначение |
|---|---|
| `task.md` | Методичка из 7 шагов по тестированию. Содержит .NET-специфичные пункты (IIS Express/IIS), которые адаптированы под FastAPI/uvicorn |
| `requirements.docx` | Формальные требования FR-01…FR-06, NFR-01…NFR-04, QR-01…QR-02, RLR-01…RLR-02 и таблица эндпоинтов |
| `ТЗ_FAST_API.docx` | Производный документ: промпт генерации, заметки ревью и трассировка требований к коду |
| `backend/` | Реализация сервиса и тесты |

## 2. Обзор проекта

Слоистая архитектура:

- `app/routers` — тонкий HTTP-слой;
- `app/services` — бизнес-логика (объект юнит-тестирования);
- `app/schemas` — Pydantic-схемы;
- `app/core` — конфигурация, bcrypt, JWT;
- `app/db/memory.py` — in-memory хранилище;
- `app/dependencies.py` — DI и проверка Bearer JWT.

Эндпоинты:

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`
- `POST /api/v1/subscriptions`
- `GET /api/v1/subscriptions`
- `PATCH /api/v1/subscriptions/{id}`
- `DELETE /api/v1/subscriptions/{id}`
- `GET /api/v1/analytics/expenses`

## 3. Соответствие требованиям

| Требование | Статус | Подтверждение |
|---|---|---|
| FR-01 Регистрация, bcrypt, 400 при ошибках | ✅ | `routers/auth.py`, `auth_service.py`, `schemas/auth.py`; unit + API-тесты |
| FR-02 Авторизация, JWT, 401 | ✅ | `auth_service.authenticate_user`, `create_access_token`; тесты |
| FR-03 Создание подписки, period week/month/year, 400 | ✅ | `subscriptions_service.create_subscription`; тесты |
| FR-04 Мягкое удаление, статусы active/paused/deleted | ✅ | `soft_delete`, `list_subscriptions`; тесты |
| FR-05 Аналитика за период | ✅ | `analytics_service`; smoke `800.0`, unit + acceptance |
| FR-06 Logout с отзывом токена | ✅ | `logout`, `revoke_token`, blacklist jti; тесты |
| NFR-01 JSON | ✅ | FastAPI/Pydantic; API-тесты |
| NFR-02 HTTP-коды 200/201/400/401/404 | ✅ | Интеграционные и приёмочные тесты |
| NFR-03 Префикс `/api/v1` | ✅ | `main.py`, `API_V1_PREFIX`; OpenAPI-тест |
| NFR-04 Bearer JWT и изоляция данных | ✅ | `get_current_user`, тесты чужих подписок → 404 |
| QR-01 Swagger | ✅ | `/docs` и `/openapi.json` проверены тестами |
| QR-02 Покрытие бизнес-логики | ✅ | 100% операторов и ветвей `app/services` |
| RLR-01 Ошибки валидации → 400, не 500 | ✅ | `validation_to_400_handler`; тесты |
| RLR-02 Строгая Pydantic-валидация | ✅ | Схемы + граничные API-тесты |

## 4. Выполнение пунктов `task.md`

| Пункт | Результат |
|---|---|
| 1. Обзор и инспекция | ✅ Проведены; см. разделы 2–3 |
| 2. Публикация на сервере разработки | ✅ `scripts/run_dev.sh` (uvicorn --reload), `scripts/run_server.sh` (uvicorn без reload). IIS не используется, так как проект не .NET |
| 3. Smoke-тесты вручную | ✅ `scripts/smoke.sh` на curl: 13 проверок, все passed |
| 4. Unit-тесты бизнес-логики | ✅ 44 unit-теста; 100% покрытие (цель 80/90 перевыполнена) |
| 5. Интеграционные тесты | ✅ 36 тестов через `TestClient` (in-process ASGI), маркер `integration` |
| 6. Приёмочные тесты на полноценном сервере | ✅ 4 теста, поднимают реальный uvicorn на свободном порту |
| 7. Мутационное тестирование | ✅ mutmut: 220 killed + 1 timeout, 0 survived из 221 |

## 5. Результаты прогонов

### Unit + integration

```text
44 passed  (unit)
36 passed  (integration)
84 passed  (всего)
```

### Покрытие

```text
app/services/analytics_service.py      42 stmt, 18 branch, 100%
app/services/auth_service.py           18 stmt,  4 branch, 100%
app/services/subscriptions_service.py  27 stmt,  6 branch, 100%
TOTAL                                  87 stmt, 28 branch, 100%
```

HTML-отчёт: `backend/htmlcov/index.html`  
XML-отчёт: `backend/coverage.xml`

### Smoke-тесты

`backend/scripts/smoke.sh`:

```text
13 passed, 0 failed
```

Проверены: регистрация 201, логин 200, создание week/month 201, аналитика
`total_expenses = 800.0`, неверный period 400, неверный диапазон 400,
доступ без токена 401, logout 200, отозванный токен 401 `Token revoked`.

### Приёмочные тесты

`tests/acceptance/test_acceptance.py`:

- OpenAPI и Swagger доступны;
- полный сценарий: регистрация → логин → 2 подписки → аналитика 800.0 →
  пауза → аналитика 300.0 → удаление → logout → 401;
- доступ без токена → 401;
- неверные входные данные → 400.

### Мутационное тестирование

Конфигурация: `backend/setup.cfg` (mutmut, только `app/services/*.py`).

```text
killed=220  survived=0  timeout=1  total=221
```

Mutation score: **100%** (timeout засчитывается как killed; это мутант
`index += 1 -> index = 1`, приводящий к бесконечному циклу и остановленный
лимитом mutmut). Полный список: `backend/mutation-report.txt`.

До усиления тестов было **33 survived** из 202 мутантов; после рефакторинга
тестов и исправления логики — **0 survived** (220 killed + 1 timeout из 221).

## 6. Найденные и исправленные дефекты

### 6.1. Месячные списания «уползали» после короткого месяца

Было: `31.01 -> 28.02 -> 28.03` (итеративный сдвиг).  
Стало: `31.01 -> 28.02 -> 31.03` (привязка к `start_date`).

Добавлена функция `billing_date(start_date, period, index)`, а
`count_charges_in_range` считает даты от `start_date`, а не от предыдущей
даты. Добавлены тесты:

- `test_monthly_billing_returns_to_anchor_after_short_month`;
- `test_monthly_billing_is_anchored_to_start_date`;
- `test_year_billing_keeps_leap_day_anchor`.

### 6.2. JWT без `sub`/`jti` мог дать 500

`get_current_user` теперь проверяет наличие `jti` и `sub`, а также
корректность `sub` как целого числа. При нарушении — `401 Invalid token`.
Добавлены тесты `test_me_with_token_missing_claims_returns_401` и
`test_me_with_non_integer_subject_returns_401`.

### 6.3. Слабые тесты, выявленные мутационным тестированием

Усилены проверки:

- точные сообщения исключений (`Email already exists`, `Invalid period...`,
  `Invalid status...`, `Subscription not found`, `Unknown period...`);
- все поля создаваемой подписки (`id`, `title`, `amount`, `period`,
  `start_date`, `status`, `user_id`);
- диапазон из одной даты (`date_from == date_to`);
- порядок подписок со статусом paused перед active (мутант `continue -> break`);
- округление до копеек на значении `0.208` (мутант `round(..., 2) -> round(..., 3)`).

## 7. Как воспроизвести

```bash
cd backend

# зависимости
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# все тесты
python -m pytest

# покрытие
python -m pytest -m "unit or integration" \
  --cov=app.services --cov-branch \
  --cov-report=term-missing --cov-report=html --cov-report=xml

# smoke (в отдельном терминале запустить сервер)
./scripts/run_dev.sh
./scripts/smoke.sh

# приёмка
python -m pytest -m acceptance

# мутации
mutmut run --max-children 4
mutmut results
```

## 8. Ограничения и замечания

- Хранилище in-memory: данные теряются при перезапуске, состояние не
  разделяется между worker'ами. Для приёмки используется один worker.
- `PATCH` позволяет перевести `deleted` обратно в `active/paused`; требование
  этого не запрещает, поэтому поведение оставлено как есть и не покрыто
  отдельным ограничением.
- `smoke.ps1` оставлен для Windows; кроссплатформенный аналог — `scripts/smoke.sh`.
- Есть одно deprecation-предупреждение Starlette про `httpx`/`httpx2`; на
  результаты тестов оно не влияет.
