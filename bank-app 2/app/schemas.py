"""Pydantic-схемы: валидация входных данных и формат ответов."""
import re
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?\d{10,15}$")



def _money_field(**kw):
    return Field(gt=0, max_digits=14, decimal_places=2, **kw)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- пользователи / авторизация ----------
class RegisterIn(BaseModel):
    email: str = Field(max_length=255, examples=["ivan@example.com"])
    password: str = Field(min_length=8, max_length=72, examples=["Passw0rdSafe"])
    full_name: str = Field(min_length=3, max_length=255, examples=["Иван Петров"])
    phone: str | None = Field(default=None, examples=["+79991234567"])

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("Некорректный email")
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Пароль слишком длинный (максимум 72 байта)")
        if not (re.search(r"[A-Za-zА-Яа-я]", v) and re.search(r"\d", v)):
            raise ValueError("Пароль должен содержать буквы и цифры")
        return v

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        if not PHONE_RE.match(v):
            raise ValueError("Телефон: 10-15 цифр, допустим ведущий +")
        return v


class LoginIn(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=72)


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    phone: str | None
    role: str
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserAdminUpdate(BaseModel):
    role: Literal["client", "employee", "admin"] | None = None
    is_active: bool | None = None


# ---------- счета ----------
class AccountCreate(BaseModel):
    currency: Literal["RUB", "USD", "EUR"] = "RUB"


class AccountOut(ORM):
    id: int
    number: str
    currency: str
    balance: Decimal
    status: str
    created_at: datetime


class AccountStaffOut(AccountOut):
    owner_name: str
    owner_email: str


# ---------- операции ----------
class TransferIn(BaseModel):
    from_account_id: int
    to_account_number: str = Field(pattern=r"^\d{20}$")
    amount: Decimal = _money_field()
    description: str | None = Field(default=None, max_length=255)


class CashOperationIn(BaseModel):
    amount: Decimal = _money_field()
    description: str | None = Field(default=None, max_length=255)


class TransactionOut(ORM):
    id: int
    from_account_id: int | None
    to_account_id: int | None
    from_number: str | None = None
    to_number: str | None = None
    amount: Decimal
    type: str
    description: str | None
    created_at: datetime


# ---------- кредиты ----------
class LoanCreate(BaseModel):
    account_id: int
    amount: Decimal = _money_field(le=10_000_000)
    term_months: int = Field(ge=3, le=120)
    monthly_income: Decimal = _money_field()
    purpose: str | None = Field(default=None, max_length=255)


class LoanDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    comment: str | None = Field(default=None, max_length=255)


class LoanOut(ORM):
    id: int
    user_id: int
    applicant: str | None = None
    account_id: int
    amount: Decimal
    term_months: int
    monthly_income: Decimal
    purpose: str | None
    monthly_payment: Decimal
    recommendation: str
    status: str
    comment: str | None
    created_at: datetime
    decided_at: datetime | None


class AuditOut(ORM):
    id: int
    user_id: int | None
    action: str
    details: str | None
    created_at: datetime
