-- BankOptima: тестовые данные.
-- Пароли хешируются в самой БД (pgcrypto, bcrypt), совместимо с bcrypt.checkpw в приложении.
CREATE EXTENSION IF NOT EXISTS pgcrypto;

INSERT INTO users (id, email, password_hash, full_name, phone, role) VALUES
 (1, 'admin@bank.local',    crypt('Admin123!',    gen_salt('bf', 12)), 'Администратор Системы', '+79990000001', 'admin'),
 (2, 'employee@bank.local', crypt('Employee123!', gen_salt('bf', 12)), 'Сергей Кузнецов',       '+79990000002', 'employee'),
 (3, 'ivan@example.com',    crypt('Client123!',   gen_salt('bf', 12)), 'Иван Петров',           '+79991112233', 'client'),
 (4, 'maria@example.com',   crypt('Client123!',   gen_salt('bf', 12)), 'Мария Сидорова',        '+79994445566', 'client'),
 (5, 'alex@example.com',    crypt('Client123!',   gen_salt('bf', 12)), 'Алексей Смирнов',       NULL,           'client');

INSERT INTO accounts (id, user_id, number, currency, balance, status) VALUES
 (1, 3, '40817810000000000001', 'RUB', 150000.00, 'active'),
 (2, 3, '40817810000000000002', 'USD',   1200.00, 'active'),
 (3, 4, '40817810000000000003', 'RUB',  87500.50, 'active'),
 (4, 5, '40817810000000000004', 'RUB',  60000.00, 'active'),
 (5, 5, '40817810000000000005', 'RUB',      0.00, 'closed');

INSERT INTO transactions (from_account_id, to_account_id, amount, type, description, created_at) VALUES
 (NULL, 1, 200000.00, 'deposit',  'Внесение наличных', now() - interval '10 days'),
 (1,    3,  25000.00, 'transfer', 'Возврат долга',     now() - interval '7 days'),
 (3,    4,  10000.00, 'transfer', 'Подарок',           now() - interval '3 days'),
 (1,    4,  25000.00, 'transfer', 'Аренда',            now() - interval '1 day'),
 (NULL, 3,  72500.50, 'deposit',  'Внесение наличных', now() - interval '12 days'),
 (NULL, 2,   1200.00, 'deposit',  'Внесение наличных', now() - interval '11 days');

INSERT INTO loan_applications
 (id, user_id, account_id, amount, term_months, monthly_income, purpose, monthly_payment, recommendation, status, decided_by, decided_at, comment)
VALUES
 (1, 3, 1, 300000.00, 24, 120000.00, 'Ремонт',      14545.99, 'approve', 'pending',  NULL, NULL, NULL),
 (2, 4, 3, 900000.00, 12,  60000.00, 'Автомобиль',  81232.48, 'reject',  'rejected', 2, now() - interval '2 days', 'Платёж превышает 50% дохода'),
 (3, 5, 4,  50000.00,  6,  45000.00, 'Техника',      8701.69, 'approve', 'pending',  NULL, NULL, NULL);

INSERT INTO audit_log (user_id, action, details) VALUES
 (1, 'login',          ''),
 (3, 'transfer',       '40817810000000000001->40817810000000000004 25000.00'),
 (2, 'loan_rejected',  'loan=2');

-- синхронизация последовательностей после вставки с явными id
SELECT setval(pg_get_serial_sequence('users', 'id'),             (SELECT MAX(id) FROM users));
SELECT setval(pg_get_serial_sequence('accounts', 'id'),          (SELECT MAX(id) FROM accounts));
SELECT setval(pg_get_serial_sequence('loan_applications', 'id'), (SELECT MAX(id) FROM loan_applications));
