"""Переводы между счетами и история операций."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Account, Transaction, User
from ..schemas import TransactionOut, TransferIn
from ..services import audit
from .accounts import get_own_account

router = APIRouter(prefix="/api", tags=["Операции"])


def with_numbers(db: Session, txs: list[Transaction]) -> list[TransactionOut]:
    ids = {i for t in txs for i in (t.from_account_id, t.to_account_id) if i}
    numbers = {a.id: a.number for a in db.scalars(select(Account).where(Account.id.in_(ids)))} if ids else {}
    result = []
    for t in txs:
        out = TransactionOut.model_validate(t)
        out.from_number = numbers.get(t.from_account_id)
        out.to_number = numbers.get(t.to_account_id)
        result.append(out)
    return result


@router.post("/transfers", response_model=TransactionOut, status_code=201, summary="Перевод между счетами")
def make_transfer(data: TransferIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    src = get_own_account(db, user, data.from_account_id)
    dst = db.scalar(select(Account).where(Account.number == data.to_account_number))
    if dst is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Счёт получателя не найден")
    if src.id == dst.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя перевести средства на тот же счёт")

    # блокируем обе строки в порядке возрастания id (защита от гонок и взаимных блокировок)
    locked = {
        a.id: a
        for a in db.scalars(
            select(Account).where(Account.id.in_([src.id, dst.id])).order_by(Account.id)
            .with_for_update().execution_options(populate_existing=True)
        )
    }
    src, dst = locked[src.id], locked[dst.id]

    if src.status != "active" or dst.status != "active":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Один из счетов закрыт")
    if src.currency != dst.currency:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Валюты счетов не совпадают")
    if src.balance < data.amount:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Недостаточно средств на счёте")

    src.balance -= data.amount
    dst.balance += data.amount
    tx = Transaction(from_account_id=src.id, to_account_id=dst.id, amount=data.amount,
                     type="transfer", description=data.description)
    db.add(tx)
    db.flush()
    audit(db, user.id, "transfer", f"{src.number}->{dst.number} {data.amount}")
    db.commit()
    db.refresh(tx)
    return with_numbers(db, [tx])[0]


@router.get("/transactions", response_model=list[TransactionOut], summary="История операций")
def list_transactions(
    account_id: int | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if account_id is not None:
        ids = [get_own_account(db, user, account_id).id]
    else:
        ids = list(db.scalars(select(Account.id).where(Account.user_id == user.id)))
    if not ids:
        return []
    txs = db.scalars(
        select(Transaction)
        .where(or_(Transaction.from_account_id.in_(ids), Transaction.to_account_id.in_(ids)))
        .order_by(Transaction.created_at.desc(), Transaction.id.desc())
        .limit(limit).offset(offset)
    ).all()
    return with_numbers(db, list(txs))
