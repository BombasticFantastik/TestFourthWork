# Subscription Manager API (ПР3, часть 2)

Готовый бэкенд-сервис управления подписками на **FastAPI**: регистрация/авторизация
(JWT + bcrypt), выход из системы (logout с отзывом токена), CRUD подписок с мягким
удалением и переводом в паузу, аналитика расходов за произвольный период с учётом
периодичности подписки.

## Структура проекта

```text
backend/
├── app/
│   ├── main.py                  # фабрика приложения, роутеры, 422 -> 400
│   ├── dependencies.py          # DI: хранилище, get_current_user (Bearer JWT + blacklist)
│   ├── core/
│   │   ├── config.py            # настройки (SECRET_KEY, срок жизни токена)
│   │   └── security.py          # bcrypt-хеширование, создание/проверка JWT
│   ├── db/memory.py             # хранилище в памяти (имитация БД)
│   ├── schemas/                 # Pydantic-схемы
│   ├── services/                # бизнес-логика (100% покрытие)
│   └── routers/                 # HTTP-слой
├── tests/
│   ├── test_*_service.py        # unit-тесты бизнес-логики
│   ├── test_api.py              # интеграционные тесты через TestClient
│   ├── test_api_edges.py        # граничные интеграционные тесты
│   └── acceptance/              # приёмочные тесты на реальном uvicorn
├── scripts/
│   ├── run_dev.sh               # uvicorn --reload
│   ├── run_server.sh            # uvicorn без reload (для приёмки)
│   └── smoke.sh                 # smoke-тесты через curl
├── pytest.ini
├── setup.cfg                    # конфигурация mutmut
├── Makefile
├── requirements.txt
└── requirements-dev.txt
```

## Запуск

### Linux / macOS

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# сервер разработки с автоперезагрузкой
./scripts/run_dev.sh
# или: python -m uvicorn app.main:app --reload
```

### Windows

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
venv\Scripts\uvicorn app.main:app --reload
```

Документация Swagger: <http://127.0.0.1:8000/docs>

> **Важно:** хранилище in-memory. Для приёмки запускайте один worker
> (`scripts/run_server.sh`), иначе состояние не будет общим между процессами.

## Тесты

```bash
cd backend

# все тесты (unit + integration + acceptance)
python -m pytest

# по слоям
python -m pytest -m unit
python -m pytest -m integration
python -m pytest -m acceptance

# покрытие бизнес-логики
python -m pytest -m "unit or integration" \
  --cov=app.services --cov-branch \
  --cov-report=term-missing --cov-report=html --cov-report=xml
```

Текущий результат: **84 теста**, покрытие `app/services` — **100% по операторам
и ветвям**. HTML-отчёт покрытия: `htmlcov/index.html`.

## Смоук-тесты (curl)

Сервер должен быть запущен в другом терминале:

```bash
./scripts/run_dev.sh
```

Затем:

```bash
./scripts/smoke.sh
# или с другим адресом:
BASE_URL=http://127.0.0.1:8000/api/v1 ./scripts/smoke.sh
```

Скрипт использует уникальный email и проверяет: регистрацию, логин, создание
подписок, аналитику (`800.0` за январь), неверный период, неверный диапазон дат,
доступ без токена, logout и повторное использование отозванного токена.

Для Windows оставлен старый PowerShell-скрипт:

```powershell
powershell -ExecutionPolicy Bypass -File .\smoke.ps1
```

## Приёмочные тесты

`tests/acceptance/test_acceptance.py` поднимает **настоящий uvicorn** на свободном
порту и проходит полный пользовательский сценарий по HTTP:

```bash
python -m pytest -m acceptance
```

## Мутационное тестирование

```bash
pip install -r requirements-dev.txt
mutmut run --max-children 4
mutmut results
```

Конфигурация находится в `setup.cfg`: мутируются только файлы `app/services/*.py`,
для прогона используются unit-тесты. Текущий результат: **220 killed + 1 timeout
из 221 мутанта** (mutation score 100%; timeout — бесконечный цикл, который
останавливается лимитом mutmut).

## Замечания по реализации

- Пароли хранятся только в виде bcrypt-хеша (`bcrypt==4.0.1`, без passlib).
- Ошибки валидации Pydantic возвращаются как `400`, а не `422` (RLR-01).
- Аналитика привязана к `start_date`: месячные списания не «уползают» после
  короткого месяца (`31.01 -> 28.02 -> 31.03`).
- JWT без обязательных claim'ов `sub`/`jti` даёт `401`, а не `500`.
- Пользователь имеет доступ только к своим подпискам (NFR-04).
