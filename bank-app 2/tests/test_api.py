from decimal import Decimal

from app.services import annuity_payment


# ---------- авторизация и валидация ----------
def test_register_and_login(client):
    r = client.post("/api/auth/register", json={"email": "Ivan@Example.com", "password": "Passw0rd1",
                                                  "full_name": "Иван Петров", "phone": "+79991234567"})
    assert r.status_code == 201
    assert r.json()["user"]["email"] == "ivan@example.com" and r.json()["user"]["role"] == "client"
    assert "password" not in r.text
    r = client.post("/api/auth/login", json={"email": "ivan@example.com", "password": "Passw0rd1"})
    assert r.status_code == 200 and r.json()["access_token"]


def test_register_duplicate_email(client):
    body = {"email": "a@b.com", "password": "Passw0rd1", "full_name": "Иван Петров"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    assert client.post("/api/auth/register", json=body).status_code == 409


def test_register_validation(client):
    base = {"email": "a@b.com", "password": "Passw0rd1", "full_name": "Иван Петров"}
    for patch in ({"password": "short1"}, {"password": "onlyletters"}, {"email": "not-an-email"}, {"phone": "abc"}, {"full_name": "Я"}):
        assert client.post("/api/auth/register", json={**base, **patch}).status_code == 422, patch


def test_password_is_hashed_in_db(client):
    from app.database import SessionLocal
    from app.models import User
    client.post("/api/auth/register", json={"email": "h@h.com", "password": "Passw0rd1", "full_name": "Хеш Тест"})
    with SessionLocal() as db:
        u = db.query(User).filter_by(email="h@h.com").one()
        assert u.password_hash.startswith("$2") and "Passw0rd1" not in u.password_hash


def test_login_wrong_password_and_sql_injection(client):
    register_body = {"email": "x@x.com", "password": "Passw0rd1", "full_name": "Икс Игрек"}
    client.post("/api/auth/register", json=register_body)
    assert client.post("/api/auth/login", json={"email": "x@x.com", "password": "wrong"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": "' OR '1'='1' --", "password": "' OR '1'='1"})
    assert r.status_code == 401


def test_login_rate_limit(client):
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "no@one.com", "password": "bad"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "no@one.com", "password": "bad"}).status_code == 429


def test_protected_endpoints_require_token(client):
    assert client.get("/api/accounts").status_code == 401
    assert client.get("/api/accounts", headers={"Authorization": "Bearer garbage"}).status_code == 401


# ---------- счета ----------
def test_account_crud(client):
    from tests.conftest import register
    h = register(client, "acc@t.com")
    acc = client.post("/api/accounts", json={"currency": "USD"}, headers=h).json()
    assert len(acc["number"]) == 20 and Decimal(acc["balance"]) == 0
    assert len(client.get("/api/accounts", headers=h).json()) == 1
    assert client.get(f"/api/accounts/{acc['id']}", headers=h).status_code == 200
    assert client.delete(f"/api/accounts/{acc['id']}", headers=h).json()["status"] == "closed"
    assert client.post("/api/accounts", json={"currency": "XXX"}, headers=h).status_code == 422


def test_cannot_access_foreign_account(client):
    from tests.conftest import register
    h1, h2 = register(client, "u1@t.com"), register(client, "u2@t.com")
    acc = client.post("/api/accounts", json={"currency": "RUB"}, headers=h1).json()
    assert client.get(f"/api/accounts/{acc['id']}", headers=h2).status_code == 404
    assert client.delete(f"/api/accounts/{acc['id']}", headers=h2).status_code == 404


def test_cannot_close_account_with_balance(client, make_client_with_account):
    h, acc = make_client_with_account("bal@t.com", "100.00")
    assert client.delete(f"/api/accounts/{acc['id']}", headers=h).status_code == 400


# ---------- переводы ----------
def test_transfer_success_updates_balances(client, make_client_with_account):
    h1, a1 = make_client_with_account("s@t.com", "1000.00")
    h2, a2 = make_client_with_account("r@t.com", "0")
    r = client.post("/api/transfers", json={"from_account_id": a1["id"], "to_account_number": a2["number"], "amount": "250.50"}, headers=h1)
    assert r.status_code == 201 and r.json()["to_number"] == a2["number"]
    assert Decimal(client.get(f"/api/accounts/{a1['id']}", headers=h1).json()["balance"]) == Decimal("749.50")
    assert Decimal(client.get(f"/api/accounts/{a2['id']}", headers=h2).json()["balance"]) == Decimal("250.50")
    hist = client.get("/api/transactions", headers=h2).json()
    assert len(hist) == 1 and hist[0]["type"] == "transfer"


def test_transfer_insufficient_funds(client, make_client_with_account):
    h1, a1 = make_client_with_account("s2@t.com", "100.00")
    h2, a2 = make_client_with_account("r2@t.com", "0")
    r = client.post("/api/transfers", json={"from_account_id": a1["id"], "to_account_number": a2["number"], "amount": "100.01"}, headers=h1)
    assert r.status_code == 400
    assert Decimal(client.get(f"/api/accounts/{a1['id']}", headers=h1).json()["balance"]) == Decimal("100.00")


def test_transfer_validation(client, make_client_with_account):
    h1, a1 = make_client_with_account("s3@t.com", "100.00")
    h2, a2 = make_client_with_account("r3@t.com", "0")
    base = {"from_account_id": a1["id"], "to_account_number": a2["number"], "amount": "10"}
    assert client.post("/api/transfers", json={**base, "amount": "-5"}, headers=h1).status_code == 422
    assert client.post("/api/transfers", json={**base, "amount": "0"}, headers=h1).status_code == 422
    assert client.post("/api/transfers", json={**base, "amount": "1.234"}, headers=h1).status_code == 422
    assert client.post("/api/transfers", json={**base, "to_account_number": "12345"}, headers=h1).status_code == 422
    assert client.post("/api/transfers", json={**base, "to_account_number": a1["number"]}, headers=h1).status_code == 400
    assert client.post("/api/transfers", json={**base, "to_account_number": "9" * 20}, headers=h1).status_code == 404
    # перевод с чужого счёта
    assert client.post("/api/transfers", json={**base, "from_account_id": a2["id"]}, headers=h1).status_code == 404


# ---------- роли ----------
def test_rbac(client, admin, staff):
    from tests.conftest import register
    h = register(client, "rb@t.com")
    assert client.get("/api/admin/stats", headers=h).status_code == 403
    assert client.get("/api/admin/users", headers=h).status_code == 403
    assert client.get("/api/admin/users", headers=staff).status_code == 403
    assert client.get("/api/admin/stats", headers=staff).status_code == 200
    assert client.get("/api/admin/users", headers=admin).status_code == 200
    assert client.get("/api/admin/audit", headers=admin).status_code == 200


def test_admin_changes_role_and_blocks_user(client, admin):
    from tests.conftest import register
    register(client, "blk@t.com")
    users = client.get("/api/admin/users?q=blk", headers=admin).json()
    uid = users[0]["id"]
    assert client.patch(f"/api/admin/users/{uid}", json={"role": "employee"}, headers=admin).json()["role"] == "employee"
    assert client.patch(f"/api/admin/users/{uid}", json={"is_active": False}, headers=admin).status_code == 200
    assert client.post("/api/auth/login", json={"email": "blk@t.com", "password": "Passw0rd1"}).status_code == 401


def test_admin_cannot_change_self(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()
    assert client.patch(f"/api/admin/users/{me['id']}", json={"role": "client"}, headers=admin).status_code == 400


# ---------- кассовые операции ----------
def test_staff_deposit_and_withdraw(client, staff, make_client_with_account):
    h, acc = make_client_with_account("cash@t.com", "500.00")
    assert client.post(f"/api/admin/accounts/{acc['id']}/withdraw", json={"amount": "200"}, headers=staff).status_code == 201
    assert Decimal(client.get(f"/api/accounts/{acc['id']}", headers=h).json()["balance"]) == Decimal("300.00")
    assert client.post(f"/api/admin/accounts/{acc['id']}/withdraw", json={"amount": "999"}, headers=staff).status_code == 400
    assert client.post(f"/api/admin/accounts/{acc['id']}/deposit", json={"amount": "10"}, headers=h).status_code == 403


# ---------- кредиты ----------
def test_annuity_payment():
    assert annuity_payment(Decimal("300000"), 24, Decimal("15")) == Decimal("14545.99")
    assert annuity_payment(Decimal("1200"), 12, Decimal("0")) == Decimal("100.00")


def test_loan_flow_approve_credits_account(client, staff, make_client_with_account):
    h, acc = make_client_with_account("loan@t.com", "0")
    r = client.post("/api/loans", json={"account_id": acc["id"], "amount": "300000", "term_months": 24, "monthly_income": "120000"}, headers=h)
    assert r.status_code == 201 and r.json()["recommendation"] == "approve" and r.json()["monthly_payment"] == "14545.99"
    loan_id = r.json()["id"]
    assert client.patch(f"/api/loans/{loan_id}/decision", json={"decision": "approved"}, headers=h).status_code == 403
    assert len(client.get("/api/loans?status=pending", headers=staff).json()) == 1
    assert client.patch(f"/api/loans/{loan_id}/decision", json={"decision": "approved", "comment": "ок"}, headers=staff).json()["status"] == "approved"
    assert Decimal(client.get(f"/api/accounts/{acc['id']}", headers=h).json()["balance"]) == Decimal("300000")
    # повторное решение невозможно
    assert client.patch(f"/api/loans/{loan_id}/decision", json={"decision": "rejected"}, headers=staff).status_code == 400


def test_loan_auto_recommendation_reject_and_cancel(client, make_client_with_account):
    h, acc = make_client_with_account("loan2@t.com", "0")
    r = client.post("/api/loans", json={"account_id": acc["id"], "amount": "900000", "term_months": 12, "monthly_income": "60000"}, headers=h)
    assert r.json()["recommendation"] == "reject"
    assert client.delete(f"/api/loans/{r.json()['id']}", headers=h).json()["status"] == "cancelled"


def test_loan_validation(client, make_client_with_account):
    h, acc = make_client_with_account("loan3@t.com", "0")
    base = {"account_id": acc["id"], "amount": "10000", "term_months": 12, "monthly_income": "50000"}
    assert client.post("/api/loans", json={**base, "term_months": 2}, headers=h).status_code == 422
    assert client.post("/api/loans", json={**base, "amount": "20000000"}, headers=h).status_code == 422
    assert client.post("/api/loans", json={**base, "monthly_income": "0"}, headers=h).status_code == 422


def test_stats(client, staff, make_client_with_account):
    make_client_with_account("st@t.com", "700.00")
    s = client.get("/api/admin/stats", headers=staff).json()
    assert s["clients_total"] == 1 and s["accounts_active"] == 1 and Decimal(s["total_balance_rub"]) == Decimal("700")
    assert s["transactions_total"] == 1
