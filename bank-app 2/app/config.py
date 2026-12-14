"""Настройки приложения. Значения читаются из переменных окружения."""
import os
from decimal import Decimal


class Settings:
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", "postgresql+psycopg2://bank:bank@localhost:5432/bank"
    )
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-change-me")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    LOAN_ANNUAL_RATE: Decimal = Decimal(os.getenv("LOAN_ANNUAL_RATE", "15"))
    # доля дохода, которую может занимать платёж по кредиту (для авто-рекомендации)
    MAX_PAYMENT_TO_INCOME: Decimal = Decimal("0.5")
    MAX_LOGIN_ATTEMPTS: int = 5
    LOGIN_WINDOW_SECONDS: int = 300


settings = Settings()
