"""Тесты используют SQLite-файл (переключается через DATABASE_URL до импорта приложения)."""
import os

os.environ["DATABASE_URL"] = "sqlite:///./test_bank.db"
os.environ["SECRET_KEY"] = "test-secret"

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal, engine
from app.main import app
from app.models import Account, Base, User
from app.routers import auth
from app.security import hash_password


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    auth._failed.clear()
    with SessionLocal() as db:
        db.add_all([
            User(email="admin@test.local", password_hash=hash_password("Admin123!"), full_name="Admin Test", role="admin"),
            User(email="staff@test.local", password_hash=hash_password("Staff123!"), full_name="Staff Test", role="employee"),
        ])
        db.commit()
    yield


@pytest.fixture
def client():
    return TestClient(app)


def _login(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture
def admin(client):
    return _login(client, "admin@test.local", "Admin123!")


@pytest.fixture
def staff(client):
    return _login(client, "staff@test.local", "Staff123!")


def register(client, email, name="Тест Клиент"):
    r = client.post("/api/auth/register", json={"email": email, "password": "Passw0rd1", "full_name": name})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture
def make_client_with_account(client, staff):
    """Создаёт клиента, открывает RUB-счёт и вносит на него сумму кассой."""
    def _make(email, amount="1000.00"):
        headers = register(client, email)
        acc = client.post("/api/accounts", json={"currency": "RUB"}, headers=headers).json()
        if float(amount) > 0:
            r = client.post(f"/api/admin/accounts/{acc['id']}/deposit", json={"amount": amount}, headers=staff)
            assert r.status_code == 201, r.text
        return headers, acc
    return _make
