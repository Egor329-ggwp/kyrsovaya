"""Бизнес-логика, не зависящая от HTTP: аудит, номера счетов, расчёт кредита."""
import secrets
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Account, AuditLog

CENT = Decimal("0.01")


def audit(db: Session, user_id: int | None, action: str, details: str = "") -> None:
    """Запись в журнал аудита. Коммитится вместе с основной операцией."""
    db.add(AuditLog(user_id=user_id, action=action, details=details[:500]))


def generate_account_number(db: Session) -> str:
    """20-значный номер вида 40817810 + 12 случайных цифр, уникальный в БД."""
    while True:
        number = "40817810" + "".join(str(secrets.randbelow(10)) for _ in range(12))
        if db.scalar(select(Account.id).where(Account.number == number)) is None:
            return number


def annuity_payment(amount: Decimal, months: int, annual_rate: Decimal) -> Decimal:
    """Аннуитетный платёж: A * r * (1+r)^n / ((1+r)^n - 1), r — месячная ставка."""
    r = annual_rate / Decimal(12) / Decimal(100)
    if r == 0:
        return (amount / months).quantize(CENT, ROUND_HALF_UP)
    k = (Decimal(1) + r) ** months
    return (amount * r * k / (k - 1)).quantize(CENT, ROUND_HALF_UP)
