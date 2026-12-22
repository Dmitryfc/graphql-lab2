# Vault — GraphQL-сервис управления пользователями и OAuth-клиентами (Лабораторная работа №2)

Костяк backend-сервиса **Vault** на Python: управление пользователями, OAuth-клиентами и журналом аудита с базовой аутентификацией по JWT (HS256), безопасным хранением паролей (Argon2id + pepper + zxcvbn), schema-first GraphQL API (Ariadne) и минимальной админ-панелью на vanilla JS.

## Стек технологий

- **FastAPI** + **Uvicorn** — асинхронный веб-фреймворк и ASGI-сервер
- **Ariadne** + **graphql-core** — schema-first GraphQL API (SDL-схема, резолверы, контекст, директивы `@isAuthenticated` / `@isAdmin`)
- **SQLAlchemy 2.x** + **Alembic** — ORM-модели (`Mapped`/`mapped_column`) и версионированные миграции БД (SQLite)
- **argon2-cffi** + **zxcvbn** — хэширование паролей Argon2id с глобальным `pepper` и проверкой стойкости (`score >= 3`)
- **python-jose** — выпуск и проверка JWT-токенов (HS256)
- **pydantic-settings** — типобезопасная конфигурация из `.env`
- **pytest** + **httpx** — автоматические тесты

## Структура проекта

```text
lab2_vault/
├── .gitignore          # Исключает .env, *.db, .venv/, __pycache__/, .pytest_cache/
├── .env.example        # Шаблон переменных окружения без реальных секретов
├── README.md           # Документация проекта
├── requirements.txt    # Список зависимостей
├── alembic.ini         # Конфигурация Alembic
├── alembic/            # Скрипты и версионированные миграции БД (versions/)
├── app/
│   ├── main.py         # Сборка FastAPI: подключение /auth, /graphql и /admin
│   ├── config.py       # Настройки приложения на базе pydantic-settings
│   ├── db/             # Декларативный Base, движок SQLAlchemy, SessionLocal и get_db
│   ├── models/         # ORM-модели: User, OAuthClient, AuditEvent
│   ├── core/           # Безопасность: Argon2id/zxcvbn, JWT (HS256), зависимости get_current_user/require_admin
│   ├── auth/           # REST-эндпоинты /auth/register, /auth/login, /auth/me и Pydantic-схемы
│   ├── graphql/        # SDL-схема (schema.graphql), контекст, директивы, резолверы и ASGI-сборка
│   ├── audit/          # Единый сервис записи бизнес-событий в audit_events
│   └── static/         # Мини-админка (vanilla JS + GraphQL) по пути /admin
├── tests/              # Автотесты pytest (пароли, REST auth, GraphQL и аудит)
└── run.py              # Точка запуска Uvicorn
```

> Файлы `.env` и `*.db` (в том числе `vault.db`) добавлены в `.gitignore` и **не попадают в репозиторий**.

## Установка

1. Клонируйте репозиторий и перейдите в директорию проекта:

```bash
git clone <URL_вашего_репозитория>
cd <папка_проекта>
```

2. Создайте и активируйте виртуальное окружение:

```powershell
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

3. Установите зависимости:

```bash
pip install -r requirements.txt
```

## Настройка

1. Скопируйте `.env.example` в `.env`:

```powershell
copy .env.example .env
```

2. Заполните секретные значения `JWT_SECRET` и `PASSWORD_PEPPER` длинными случайными строками. Пример содержимого `.env` (без реальных секретов):

```dotenv
DATABASE_URL=sqlite:///./vault.db
JWT_SECRET=replace_with_a_long_random_string
JWT_ALGORITHM=HS256
ACCESS_TOKEN_TTL_MIN=60
PASSWORD_PEPPER=replace_with_another_long_random_string
PASSWORD_MIN_LENGTH=12
ENVIRONMENT=development
APP_NAME=Vault
```

## Запуск

1. Примените миграции БД:

```bash
alembic upgrade head
```

2. Запустите сервер:

```bash
python run.py
```

Доступные адреса после запуска:
- **Swagger UI (REST `/auth/*`):** `http://127.0.0.1:8000/docs`
- **GraphQL Playground:** `http://127.0.0.1:8000/graphql`
- **Мини-админка:** `http://127.0.0.1:8000/admin`

## Пример GraphQL-запроса

Заголовок запроса:

```http
Authorization: Bearer <access_token>
```

Запрос (`POST /graphql/`):

```graphql
query {
  me {
    id
    email
    isAdmin
    createdAt
  }
}
```

Ожидаемый ответ:

```json
{
  "data": {
    "me": {
      "id": "1",
      "email": "admin@example.com",
      "isAdmin": true,
      "createdAt": "2026-12-22T06:45:00+00:00"
    }
  }
}
```

## Запуск тестов

```bash
pytest -v
```