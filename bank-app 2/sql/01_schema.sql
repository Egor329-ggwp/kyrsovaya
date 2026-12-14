-- BankOptima: схема БД (PostgreSQL 14+)
-- Запуск: psql -U bank -d bank -f sql/01_schema.sql

DROP TABLE IF EXISTS audit_log, loan_applications, transactions, accounts, users CASCADE;

CREATE TABLE users (
    id            SERIAL PRIMARY KEY,
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(100) NOT NULL,                 -- bcrypt, пароль в открытом виде не хранится
    full_name     VARCHAR(255) NOT NULL,
    phone         VARCHAR(20),
    role          VARCHAR(20)  NOT NULL DEFAULT 'client',
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT ck_users_role CHECK (role IN ('client', 'employee', 'admin'))
);

CREATE TABLE accounts (
    id         SERIAL PRIMARY KEY,
    user_id    INTEGER       NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    number     VARCHAR(20)   NOT NULL UNIQUE,
    currency   VARCHAR(3)    NOT NULL DEFAULT 'RUB',
    balance    NUMERIC(14,2) NOT NULL DEFAULT 0,
    status     VARCHAR(10)   NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT ck_accounts_balance_nonneg CHECK (balance >= 0),
    CONSTRAINT ck_accounts_currency CHECK (currency IN ('RUB', 'USD', 'EUR')),
    CONSTRAINT ck_accounts_status   CHECK (status IN ('active', 'closed'))
);
CREATE INDEX ix_accounts_user_id ON accounts(user_id);

CREATE TABLE transactions (
    id              SERIAL PRIMARY KEY,
    from_account_id INTEGER REFERENCES accounts(id) ON DELETE RESTRICT,
    to_account_id   INTEGER REFERENCES accounts(id) ON DELETE RESTRICT,
    amount          NUMERIC(14,2) NOT NULL,
    type            VARCHAR(15)   NOT NULL,
    description     VARCHAR(255),
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT ck_tx_amount_positive CHECK (amount > 0),
    CONSTRAINT ck_tx_type CHECK (type IN ('transfer', 'deposit', 'withdrawal', 'loan')),
    CONSTRAINT ck_tx_has_account CHECK (from_account_id IS NOT NULL OR to_account_id IS NOT NULL)
);
CREATE INDEX ix_transactions_from ON transactions(from_account_id);
CREATE INDEX ix_transactions_to ON transactions(to_account_id);
CREATE INDEX ix_transactions_created_at ON transactions(created_at);

CREATE TABLE loan_applications (
    id              SERIAL PRIMARY KEY,
    user_id         INTEGER       NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    account_id      INTEGER       NOT NULL REFERENCES accounts(id) ON DELETE RESTRICT,
    amount          NUMERIC(14,2) NOT NULL,
    term_months     INTEGER       NOT NULL,
    monthly_income  NUMERIC(14,2) NOT NULL,
    purpose         VARCHAR(255),
    monthly_payment NUMERIC(14,2) NOT NULL,
    recommendation  VARCHAR(10)   NOT NULL,
    status          VARCHAR(10)   NOT NULL DEFAULT 'pending',
    decided_by      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    decided_at      TIMESTAMPTZ,
    comment         VARCHAR(255),
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT ck_loan_amount CHECK (amount > 0 AND amount <= 10000000),
    CONSTRAINT ck_loan_term CHECK (term_months BETWEEN 3 AND 120),
    CONSTRAINT ck_loan_income CHECK (monthly_income > 0),
    CONSTRAINT ck_loan_status CHECK (status IN ('pending', 'approved', 'rejected', 'cancelled')),
    CONSTRAINT ck_loan_recommendation CHECK (recommendation IN ('approve', 'reject'))
);
CREATE INDEX ix_loans_user_id ON loan_applications(user_id);
CREATE INDEX ix_loans_status ON loan_applications(status);

CREATE TABLE audit_log (
    id         SERIAL PRIMARY KEY,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action     VARCHAR(50) NOT NULL,
    details    VARCHAR(500),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_created_at ON audit_log(created_at);
