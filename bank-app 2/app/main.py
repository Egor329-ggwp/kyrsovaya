"""Точка входа: FastAPI-приложение BankOptima."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError

from .routers import accounts, admin, auth, loans, transactions

app = FastAPI(
    title="BankOptima API",
    version="1.0.0",
    description="Веб-приложение для оптимизации работы банка: счета, переводы, кредитные заявки, "
                "кассовые операции сотрудников, статистика и аудит.",
)

for r in (auth.router, accounts.router, transactions.router, loans.router, admin.router):
    app.include_router(r)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'"
    return response


@app.exception_handler(IntegrityError)
async def integrity_handler(request: Request, exc: IntegrityError):
    """Нарушение ограничений БД (UNIQUE, CHECK, FK) -> 409 вместо 500."""
    return JSONResponse(status_code=409, content={"detail": "Операция нарушает ограничения целостности данных"})


@app.get("/api/health", tags=["Служебное"], summary="Проверка работоспособности")
def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "static", html=True), name="static")
