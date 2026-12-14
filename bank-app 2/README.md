# BankOptima — веб-приложение для оптимизации работы банка

Курсовая работа. Серверная часть на **FastAPI + PostgreSQL**, клиентская часть на **HTML/CSS/JS** (без фреймворков).

## Возможности
- **Клиент:** регистрация и вход, открытие/закрытие счетов (RUB/USD/EUR), переводы по номеру счёта, история операций, онлайн-заявка на кредит с расчётом аннуитетного платежа.
- **Сотрудник:** очередь кредитных заявок с авто-рекомендацией, одобрение/отклонение (при одобрении сумма зачисляется на счёт), кассовые операции, статистика банка.
- **Администратор:** управление пользователями (роль, блокировка), журнал аудита.

## Структура репозитория
```
app/            серверный код (main.py, models.py, schemas.py, security.py, deps.py, services.py, routers/)
static/         веб-интерфейс (index.html, style.css, app.js)
sql/            01_schema.sql (создание таблиц), 02_seed.sql (тестовые данные)
tests/          автотесты pytest
docs/           openapi.json, postman_collection.json, er_diagram.png, architecture.png, usecases.png
screenshots/    скриншоты ключевых сценариев (вне кода приложения)
tools/          build_docs.py — генерация документации
report/         отчёт (пояснительная записка)
```

## Требования
Python 3.11+ и PostgreSQL 14+ (или Docker + Docker Compose).

## Переменные окружения
| Переменная | Назначение | По умолчанию |
|---|---|---|
| `DATABASE_URL` | строка подключения SQLAlchemy | `postgresql+psycopg2://bank:bank@localhost:5432/bank` |
| `SECRET_KEY` | секрет подписи JWT (**обязательно сменить**) | `dev-secret-change-me` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | срок жизни токена | `60` |
| `LOAN_ANNUAL_RATE` | годовая ставка по кредиту, % | `15` |

Образец — файл `.env.example`.

## Запуск в Docker (рекомендуется)
```bash
docker compose up --build
```
Приложение: http://localhost:8000 · Swagger UI: http://localhost:8000/docs · ReDoc: http://localhost:8000/redoc  
При первом запуске PostgreSQL сам выполнит `sql/01_schema.sql` и `sql/02_seed.sql`.
Чтобы пересоздать БД с нуля: `docker compose down -v && docker compose up --build`.

## Локальный запуск без Docker
```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# БД (один раз)
psql -U postgres -c "CREATE USER bank WITH PASSWORD 'bank';"
psql -U postgres -c "CREATE DATABASE bank OWNER bank;"
psql -U postgres -d bank -c "CREATE EXTENSION IF NOT EXISTS pgcrypto;"   # нужно для seed (хеширование паролей)
psql -U bank -d bank -f sql/01_schema.sql
psql -U bank -d bank -f sql/02_seed.sql

export SECRET_KEY="длинная-случайная-строка"   # Windows PowerShell: $env:SECRET_KEY="..."
uvicorn app.main:app --reload
```

## Тестовые пользователи (seed)
| Роль | Email | Пароль |
|---|---|---|
| Администратор | admin@bank.local | Admin123! |
| Сотрудник | employee@bank.local | Employee123! |
| Клиент | ivan@example.com | Client123! |
| Клиент | maria@example.com | Client123! |
| Клиент | alex@example.com | Client123! |

Перед публикацией приложения на хостинге смените пароли и `SECRET_KEY`.

## Автотесты
```bash
pytest -v
```
Тесты используют временную SQLite-базу (`test_bank.db`), PostgreSQL для них не нужен.

## Документация API
- Интерактивная: `/docs` (Swagger UI) и `/openapi.json` на запущенном сервере.
- Файлы: `docs/openapi.json` (OpenAPI 3.0), `docs/postman_collection.json` (импорт в Postman; переменная `token` — JWT из `/api/auth/login`).
- ER-диаграмма: `docs/er_diagram.png`.

## Безопасность (кратко)
bcrypt-хеширование паролей · JWT с ограничением срока · ролевая модель (client/employee/admin) · ORM с параметризованными запросами · валидация Pydantic + CHECK/UNIQUE/FK в БД · блокировки строк при переводах · ограничение попыток входа · журнал аудита · заголовки безопасности и CSP · экранирование вывода во фронтенде.
