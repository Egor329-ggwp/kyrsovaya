"""Служебные функции: пользователи, кассовые операции, статистика, аудит."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import admin_only, staff_only
from ..models import Account, AuditLog, LoanApplication, Transaction, User
from ..schemas import (AccountStaffOut, AuditOut, CashOperationIn, TransactionOut,
                       UserAdminUpdate, UserOut)
from ..services import audit
from .transactions import with_numbers

router = APIRouter(prefix="/api/admin", tags=["Администрирование"])


# ---------- пользователи (только admin) ----------
@router.get("/users", response_model=list[UserOut], summary="Список пользователей")
def list_users(q: str | None = Query(None, max_length=100), limit: int = Query(50, ge=1, le=200),
               offset: int = Query(0, ge=0), _: User = Depends(admin_only), db: Session = Depends(get_db)):
    query = select(User).order_by(User.id)
    if q:
        like = f"%{q}%"
        query = query.where(User.email.ilike(like) | User.full_name.ilike(like))
    return db.scalars(query.limit(limit).offset(offset)).all()


@router.patch("/users/{user_id}", response_model=UserOut, summary="Изменить роль / заблокировать")
def update_user(user_id: int, data: UserAdminUpdate, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Пользователь не найден")
    if target.id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя менять собственную роль или статус")
    if data.role is not None:
        target.role = data.role
    if data.is_active is not None:
        target.is_active = data.is_active
    audit(db, admin.id, "user_update", f"user={target.id} role={target.role} active={target.is_active}")
    db.commit()
    db.refresh(target)
    return target


# ---------- счета и кассовые операции (сотрудник, admin) ----------
@router.get("/accounts", response_model=list[AccountStaffOut], summary="Поиск счетов")
def search_accounts(q: str | None = Query(None, max_length=100), limit: int = Query(50, ge=1, le=200),
                    _: User = Depends(staff_only), db: Session = Depends(get_db)):
    query = select(Account, User).join(User, User.id == Account.user_id).order_by(Account.id)
    if q:
        like = f"%{q}%"
        query = query.where(Account.number.like(like) | User.full_name.ilike(like) | User.email.ilike(like))
    rows = db.execute(query.limit(limit)).all()
    return [AccountStaffOut(id=a.id, number=a.number, currency=a.currency, balance=a.balance, status=a.status,
                            created_at=a.created_at, owner_name=u.full_name, owner_email=u.email) for a, u in rows]


def _cash_operation(db: Session, staff: User, account_id: int, data: CashOperationIn, sign: int) -> TransactionOut:
    acc = db.scalar(select(Account).where(Account.id == account_id)
                    .with_for_update().execution_options(populate_existing=True))
    if acc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Счёт не найден")
    if acc.status != "active":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Счёт закрыт")
    if sign < 0 and acc.balance < data.amount:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Недостаточно средств на счёте")
    acc.balance += data.amount * sign
    tx = Transaction(
        from_account_id=acc.id if sign < 0 else None,
        to_account_id=acc.id if sign > 0 else None,
        amount=data.amount, type="deposit" if sign > 0 else "withdrawal",
        description=data.description or ("Внесение наличных" if sign > 0 else "Выдача наличных"),
    )
    db.add(tx)
    db.flush()
    audit(db, staff.id, tx.type, f"account={acc.number} amount={data.amount}")
    db.commit()
    db.refresh(tx)
    return with_numbers(db, [tx])[0]


@router.post("/accounts/{account_id}/deposit", response_model=TransactionOut, status_code=201,
             summary="Внесение наличных на счёт")
def deposit(account_id: int, data: CashOperationIn, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    return _cash_operation(db, staff, account_id, data, +1)


@router.post("/accounts/{account_id}/withdraw", response_model=TransactionOut, status_code=201,
             summary="Выдача наличных со счёта")
def withdraw(account_id: int, data: CashOperationIn, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    return _cash_operation(db, staff, account_id, data, -1)


# ---------- статистика и аудит ----------
@router.get("/stats", summary="Сводная статистика банка")
def stats(_: User = Depends(staff_only), db: Session = Depends(get_db)):
    day_ago = datetime.now(timezone.utc) - timedelta(hours=24)
    loans = dict(db.execute(select(LoanApplication.status, func.count()).group_by(LoanApplication.status)).all())
    total_rub = db.scalar(select(func.coalesce(func.sum(Account.balance), 0))
                          .where(Account.currency == "RUB", Account.status == "active"))
    return {
        "users_total": db.scalar(select(func.count(User.id))),
        "clients_total": db.scalar(select(func.count(User.id)).where(User.role == "client")),
        "accounts_active": db.scalar(select(func.count(Account.id)).where(Account.status == "active")),
        "total_balance_rub": str(Decimal(str(total_rub))),
        "transactions_total": db.scalar(select(func.count(Transaction.id))),
        "transactions_24h": db.scalar(select(func.count(Transaction.id)).where(Transaction.created_at >= day_ago)),
        "loans_by_status": {s: loans.get(s, 0) for s in ("pending", "approved", "rejected", "cancelled")},
    }


@router.get("/audit", response_model=list[AuditOut], summary="Журнал аудита")
def audit_log(limit: int = Query(100, ge=1, le=500), _: User = Depends(admin_only), db: Session = Depends(get_db)):
    return db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
