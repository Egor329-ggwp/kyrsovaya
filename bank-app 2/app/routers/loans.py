"""Кредитные заявки: подача клиентом, обработка сотрудником."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user, staff_only
from ..models import Account, LoanApplication, Transaction, User
from ..schemas import LoanCreate, LoanDecision, LoanOut
from ..services import annuity_payment, audit
from .accounts import get_own_account

router = APIRouter(prefix="/api/loans", tags=["Кредиты"])


def _to_out(db: Session, loans: list[LoanApplication]) -> list[LoanOut]:
    ids = {l.user_id for l in loans}
    names = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}
    out = []
    for l in loans:
        item = LoanOut.model_validate(l)
        item.applicant = names.get(l.user_id)
        out.append(item)
    return out


@router.post("", response_model=LoanOut, status_code=201, summary="Подать заявку на кредит")
def create_loan(data: LoanCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    acc = get_own_account(db, user, data.account_id)
    if acc.status != "active":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Счёт зачисления закрыт")
    payment = annuity_payment(data.amount, data.term_months, settings.LOAN_ANNUAL_RATE)
    # авто-рекомендация: платёж не должен превышать заданную долю дохода
    recommendation = "approve" if payment <= data.monthly_income * settings.MAX_PAYMENT_TO_INCOME else "reject"
    loan = LoanApplication(user_id=user.id, account_id=acc.id, amount=data.amount, term_months=data.term_months,
                           monthly_income=data.monthly_income, purpose=data.purpose,
                           monthly_payment=payment, recommendation=recommendation)
    db.add(loan)
    db.flush()
    audit(db, user.id, "loan_create", f"loan={loan.id} amount={loan.amount}")
    db.commit()
    db.refresh(loan)
    return _to_out(db, [loan])[0]


@router.get("", response_model=list[LoanOut], summary="Список заявок (клиент — свои, сотрудник — все)")
def list_loans(
    status_filter: str | None = Query(None, alias="status", pattern="^(pending|approved|rejected|cancelled)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = select(LoanApplication).order_by(LoanApplication.id.desc())
    if user.role == "client":
        q = q.where(LoanApplication.user_id == user.id)
    if status_filter:
        q = q.where(LoanApplication.status == status_filter)
    return _to_out(db, list(db.scalars(q)))


@router.delete("/{loan_id}", response_model=LoanOut, summary="Отозвать свою заявку")
def cancel_loan(loan_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    loan = db.get(LoanApplication, loan_id)
    if loan is None or loan.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Заявка не найдена")
    if loan.status != "pending":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Отозвать можно только заявку на рассмотрении")
    loan.status = "cancelled"
    audit(db, user.id, "loan_cancel", f"loan={loan.id}")
    db.commit()
    db.refresh(loan)
    return _to_out(db, [loan])[0]


@router.patch("/{loan_id}/decision", response_model=LoanOut, summary="Решение по заявке (сотрудник)")
def decide_loan(loan_id: int, data: LoanDecision, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    loan = db.scalar(select(LoanApplication).where(LoanApplication.id == loan_id)
                     .with_for_update().execution_options(populate_existing=True))
    if loan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Заявка не найдена")
    if loan.status != "pending":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Заявка уже обработана")

    if data.decision == "approved":
        acc = db.scalar(select(Account).where(Account.id == loan.account_id)
                        .with_for_update().execution_options(populate_existing=True))
        if acc.status != "active":
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Счёт зачисления закрыт")
        acc.balance += loan.amount
        db.add(Transaction(to_account_id=acc.id, amount=loan.amount, type="loan",
                           description=f"Выдача кредита по заявке №{loan.id}"))
    loan.status = data.decision
    loan.comment = data.comment
    loan.decided_by = staff.id
    loan.decided_at = datetime.now(timezone.utc)
    audit(db, staff.id, f"loan_{data.decision}", f"loan={loan.id}")
    db.commit()
    db.refresh(loan)
    return _to_out(db, [loan])[0]
