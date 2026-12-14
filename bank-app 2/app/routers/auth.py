"""Регистрация, вход, профиль."""
import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import LoginIn, RegisterIn, TokenOut, UserOut
from ..security import DUMMY_HASH, create_access_token, hash_password, verify_password
from ..services import audit

router = APIRouter(prefix="/api/auth", tags=["Авторизация"])

_failed: dict[str, list[float]] = {}  # email -> метки времени неудачных попыток


def _check_rate_limit(email: str) -> None:
    now = time.time()
    attempts = [t for t in _failed.get(email, []) if now - t < settings.LOGIN_WINDOW_SECONDS]
    _failed[email] = attempts
    if len(attempts) >= settings.MAX_LOGIN_ATTEMPTS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Слишком много попыток входа. Повторите позже")


@router.post("/register", response_model=TokenOut, status_code=201, summary="Регистрация клиента")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.email == data.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Пользователь с таким email уже существует")
    user = User(email=data.email, password_hash=hash_password(data.password),
                full_name=data.full_name, phone=data.phone, role="client")
    db.add(user)
    db.flush()
    audit(db, user.id, "register", f"email={user.email}")
    db.commit()
    db.refresh(user)
    return TokenOut(access_token=create_access_token(user.id, user.role), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut, summary="Вход")
def login(data: LoginIn, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    _check_rate_limit(email)
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    if not user or not ok or not user.is_active:
        _failed.setdefault(email, []).append(time.time())
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")
    _failed.pop(email, None)
    audit(db, user.id, "login", "")
    db.commit()
    return TokenOut(access_token=create_access_token(user.id, user.role), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut, summary="Текущий пользователь")
def me(user: User = Depends(get_current_user)):
    return user
