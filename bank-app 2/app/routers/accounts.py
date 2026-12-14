"""CRUD по банковским счетам клиента."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Account, User
from ..schemas import AccountCreate, AccountOut
from ..services import audit, generate_account_number

router = APIRouter(prefix="/api/accounts", tags=["Счета"])


def get_own_account(db: Session, user: User, account_id: int) -> Account:
    acc = db.get(Account, account_id)
    # чужой счёт неотличим от несуществующего (не раскрываем факт существования)
    if acc is None or acc.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Счёт не найден")
    return acc


@router.get("", response_model=list[AccountOut], summary="Список моих счетов")
def list_accounts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Account).where(Account.user_id == user.id).order_by(Account.id)).all()


@router.post("", response_model=AccountOut, status_code=201, summary="Открыть счёт")
def open_account(data: AccountCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    acc = Account(user_id=user.id, number=generate_account_number(db), currency=data.currency)
    db.add(acc)
    db.flush()
    audit(db, user.id, "account_open", f"account={acc.number} currency={acc.currency}")
    db.commit()
    db.refresh(acc)
    return acc


@router.get("/{account_id}", response_model=AccountOut, summary="Получить счёт")
def get_account(account_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_own_account(db, user, account_id)


@router.delete("/{account_id}", response_model=AccountOut, summary="Закрыть счёт (нулевой баланс)")
def close_account(account_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    acc = get_own_account(db, user, account_id)
    if acc.status == "closed":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Счёт уже закрыт")
    if acc.balance != 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя закрыть счёт с ненулевым балансом")
    acc.status = "closed"
    audit(db, user.id, "account_close", f"account={acc.number}")
    db.commit()
    db.refresh(acc)
    return acc
