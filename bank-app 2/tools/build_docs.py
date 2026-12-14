"""Генерация документации: OpenAPI (docs/openapi.json), Postman-коллекция, ER-диаграмма и схема архитектуры.
Запуск из корня проекта:  python tools/build_docs.py
(нужны пакет graphviz и утилита dot; для JSON-файлов дополнительных зависимостей нет)
Актуальный OpenAPI всегда доступен и на работающем сервере: http://localhost:8000/openapi.json
"""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
DOCS.mkdir(exist_ok=True)

# (метод, путь, тег, описание, роль, тело запроса (пример) | None, коды ответов)
ENDPOINTS = [
    ("POST", "/api/auth/register", "Авторизация", "Регистрация клиента", "—", {"email": "ivan@example.com", "password": "Passw0rd1", "full_name": "Иван Петров", "phone": "+79991234567"}, "201, 409, 422"),
    ("POST", "/api/auth/login", "Авторизация", "Вход, получение JWT", "—", {"email": "ivan@example.com", "password": "Client123!"}, "200, 401, 429"),
    ("GET", "/api/auth/me", "Авторизация", "Текущий пользователь", "любая", None, "200, 401"),
    ("GET", "/api/accounts", "Счета", "Список моих счетов", "любая", None, "200, 401"),
    ("POST", "/api/accounts", "Счета", "Открыть счёт", "любая", {"currency": "RUB"}, "201, 401, 422"),
    ("GET", "/api/accounts/{account_id}", "Счета", "Получить счёт", "владелец", None, "200, 401, 404"),
    ("DELETE", "/api/accounts/{account_id}", "Счета", "Закрыть счёт (баланс = 0)", "владелец", None, "200, 400, 404"),
    ("POST", "/api/transfers", "Операции", "Перевод между счетами", "владелец списываемого счёта", {"from_account_id": 1, "to_account_number": "40817810000000000003", "amount": "1500.00", "description": "Оплата"}, "201, 400, 404, 422"),
    ("GET", "/api/transactions", "Операции", "История операций (account_id, limit, offset)", "любая", None, "200, 401, 404"),
    ("POST", "/api/loans", "Кредиты", "Подать заявку на кредит", "клиент", {"account_id": 1, "amount": "300000", "term_months": 24, "monthly_income": "120000", "purpose": "Ремонт"}, "201, 400, 404, 422"),
    ("GET", "/api/loans", "Кредиты", "Список заявок (клиент — свои, сотрудник — все; ?status=)", "любая", None, "200, 401, 422"),
    ("DELETE", "/api/loans/{loan_id}", "Кредиты", "Отозвать свою заявку", "владелец", None, "200, 400, 404"),
    ("PATCH", "/api/loans/{loan_id}/decision", "Кредиты", "Решение по заявке", "employee, admin", {"decision": "approved", "comment": "Одобрено"}, "200, 400, 403, 404"),
    ("GET", "/api/admin/accounts", "Администрирование", "Поиск счетов (?q=)", "employee, admin", None, "200, 403"),
    ("POST", "/api/admin/accounts/{account_id}/deposit", "Администрирование", "Внесение наличных", "employee, admin", {"amount": "5000.00"}, "201, 400, 403, 404, 422"),
    ("POST", "/api/admin/accounts/{account_id}/withdraw", "Администрирование", "Выдача наличных", "employee, admin", {"amount": "1000.00"}, "201, 400, 403, 404, 422"),
    ("GET", "/api/admin/stats", "Администрирование", "Сводная статистика", "employee, admin", None, "200, 403"),
    ("GET", "/api/admin/users", "Администрирование", "Список пользователей (?q=)", "admin", None, "200, 403"),
    ("PATCH", "/api/admin/users/{user_id}", "Администрирование", "Изменить роль / заблокировать", "admin", {"role": "employee", "is_active": True}, "200, 400, 403, 404"),
    ("GET", "/api/admin/audit", "Администрирование", "Журнал аудита", "admin", None, "200, 403"),
    ("GET", "/api/health", "Служебное", "Проверка работоспособности", "—", None, "200"),
]


def build_openapi():
    paths = {}
    for method, path, tag, summary, role, body, codes in ENDPOINTS:
        op = {"tags": [tag], "summary": summary, "description": f"Доступ: {role}.",
              "responses": {c.strip(): {"description": "Ответ " + c.strip()} for c in codes.split(",")}}
        params = [{"name": n, "in": "path", "required": True, "schema": {"type": "integer"}}
                  for n in __import__("re").findall(r"{(\w+)}", path)]
        if params:
            op["parameters"] = params
        if role not in ("—",):
            op["security"] = [{"bearerAuth": []}]
        if body is not None:
            op["requestBody"] = {"required": True, "content": {"application/json": {"schema": {"type": "object"}, "example": body}}}
        paths.setdefault(path, {})[method.lower()] = op
    spec = {"openapi": "3.0.3",
            "info": {"title": "BankOptima API", "version": "1.0.0",
                     "description": "Описание REST API. Полная автогенерируемая версия — /openapi.json на запущенном сервере."},
            "servers": [{"url": "http://localhost:8000"}],
            "components": {"securitySchemes": {"bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}}},
            "paths": paths}
    (DOCS / "openapi.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")


def build_postman():
    folders = {}
    for method, path, tag, summary, role, body, codes in ENDPOINTS:
        url_path = [p.replace("{", ":").replace("}", "") for p in path.strip("/").split("/")]
        req = {"method": method, "header": [{"key": "Content-Type", "value": "application/json"}],
               "url": {"raw": "{{baseUrl}}" + path, "host": ["{{baseUrl}}"], "path": url_path}}
        if role != "—":
            req["auth"] = {"type": "bearer", "bearer": [{"key": "token", "value": "{{token}}", "type": "string"}]}
        if body is not None:
            req["body"] = {"mode": "raw", "raw": json.dumps(body, ensure_ascii=False, indent=2)}
        folders.setdefault(tag, []).append({"name": f"{method} {summary}", "request": req})
    coll = {"info": {"name": "BankOptima API", "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
            "variable": [{"key": "baseUrl", "value": "http://localhost:8000"}, {"key": "token", "value": ""}],
            "item": [{"name": t, "item": items} for t, items in folders.items()]}
    (DOCS / "postman_collection.json").write_text(json.dumps(coll, ensure_ascii=False, indent=2), encoding="utf-8")


def build_diagrams():
    from graphviz import Digraph
    g = Digraph("ER", format="png", graph_attr={"rankdir": "BT", "dpi": "170", "pad": "0.3", "nodesep": "0.5", "ranksep": "0.9"},
                node_attr={"shape": "plain", "fontname": "DejaVu Sans"}, edge_attr={"fontname": "DejaVu Sans", "fontsize": "11"})

    def table(name, cols):
        rows = "".join(f'<TR><TD ALIGN="LEFT" PORT="{c[0]}_l">{c[1]}</TD><TD ALIGN="LEFT" PORT="{c[0]}"><FONT COLOR="#555555">{c[2]}</FONT></TD></TR>' for c in cols)
        return f'<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="4"><TR><TD COLSPAN="2" BGCOLOR="#0b5fff"><FONT COLOR="white"><B>{name}</B></FONT></TD></TR>{rows}</TABLE>>'

    g.node("users", table("users", [("id", "<B>PK</B> id", "serial"), ("email", "email (UQ)", "varchar(255)"), ("password_hash", "password_hash", "varchar(100)"), ("full_name", "full_name", "varchar(255)"), ("phone", "phone", "varchar(20)"), ("role", "role (CK)", "varchar(20)"), ("is_active", "is_active", "boolean"), ("created_at", "created_at", "timestamptz")]))
    g.node("accounts", table("accounts", [("id", "<B>PK</B> id", "serial"), ("user_id", "<I>FK</I> user_id", "int"), ("number", "number (UQ)", "varchar(20)"), ("currency", "currency (CK)", "varchar(3)"), ("balance", "balance (CK &gt;= 0)", "numeric(14,2)"), ("status", "status (CK)", "varchar(10)"), ("created_at", "created_at", "timestamptz")]))
    g.node("transactions", table("transactions", [("id", "<B>PK</B> id", "serial"), ("from_account_id", "<I>FK</I> from_account_id", "int, null"), ("to_account_id", "<I>FK</I> to_account_id", "int, null"), ("amount", "amount (CK &gt; 0)", "numeric(14,2)"), ("type", "type (CK)", "varchar(15)"), ("description", "description", "varchar(255)"), ("created_at", "created_at", "timestamptz")]))
    g.node("loans", table("loan_applications", [("id", "<B>PK</B> id", "serial"), ("user_id", "<I>FK</I> user_id", "int"), ("account_id", "<I>FK</I> account_id", "int"), ("amount", "amount (CK)", "numeric(14,2)"), ("term_months", "term_months (CK)", "int"), ("monthly_income", "monthly_income", "numeric(14,2)"), ("monthly_payment", "monthly_payment", "numeric(14,2)"), ("recommendation", "recommendation (CK)", "varchar(10)"), ("status", "status (CK)", "varchar(10)"), ("decided_by", "<I>FK</I> decided_by", "int, null"), ("decided_at", "decided_at", "timestamptz"), ("comment", "comment", "varchar(255)"), ("created_at", "created_at", "timestamptz")]))
    g.node("audit", table("audit_log", [("id", "<B>PK</B> id", "serial"), ("user_id", "<I>FK</I> user_id", "int, null"), ("action", "action", "varchar(50)"), ("details", "details", "varchar(500)"), ("created_at", "created_at", "timestamptz")]))
    g.edge("transactions", "accounts", label="from_account_id (N:0..1)")
    g.edge("transactions", "accounts", label="to_account_id (N:0..1)")
    g.edge("loans", "accounts", label="account_id (N:1)")
    g.edge("accounts", "users", label="user_id (N:1)")
    g.edge("loans", "users", label="user_id (N:1)")
    g.edge("loans", "users", label="decided_by (N:0..1)", style="dashed")
    g.edge("audit", "users", label="user_id (N:0..1)", style="dashed")
    g.render("er_diagram", directory=str(DOCS), cleanup=True)

    a = Digraph("ARCH", format="png", graph_attr={"rankdir": "TB", "dpi": "170", "pad": "0.3", "nodesep": "0.4", "ranksep": "0.7"},
                node_attr={"shape": "box", "style": "rounded,filled", "fillcolor": "#eef3ff", "color": "#0b5fff", "fontname": "DejaVu Sans"}, edge_attr={"fontname": "DejaVu Sans", "fontsize": "10"})
    a.node("browser", "Браузер\n(HTML + CSS + JS)")
    with a.subgraph(name="cluster_app") as c:
        c.attr(label="Сервер приложения (FastAPI, Uvicorn)", fontname="DejaVu Sans", style="rounded", color="#888888")
        c.node("mw", "Middleware\n(заголовки безопасности)")
        c.node("routers", "Роутеры\nauth · accounts · transactions\nloans · admin")
        c.node("deps", "Зависимости\nJWT + RBAC")
        c.node("schemas", "Pydantic-схемы\n(валидация)")
        c.node("services", "Сервисы\n(аннуитет, аудит)")
        c.node("orm", "SQLAlchemy ORM")
    a.node("db", "PostgreSQL\n(ограничения, индексы)", fillcolor="#e5f5ea", color="#1b7f3b")
    a.edge("browser", "mw", label="HTTP/JSON + Bearer JWT")
    a.edge("mw", "routers"); a.edge("routers", "deps"); a.edge("routers", "schemas"); a.edge("routers", "services"); a.edge("routers", "orm")
    a.edge("orm", "db", label="SQL (параметризованный)")
    a.render("architecture", directory=str(DOCS), cleanup=True)

    u = Digraph("UC", format="png", graph_attr={"rankdir": "LR", "dpi": "170", "pad": "0.3", "nodesep": "0.25"}, node_attr={"fontname": "DejaVu Sans"}, edge_attr={"arrowhead": "none"})
    for actor, label in (("client", "Клиент"), ("employee", "Сотрудник"), ("admin", "Администратор")):
        u.node(actor, label, shape="box", style="filled", fillcolor="#fff3cd")
    uc = {"c1": "Регистрация / вход", "c2": "Управление счетами", "c3": "Перевод средств", "c4": "Просмотр истории", "c5": "Заявка на кредит",
          "e1": "Обработка заявок", "e2": "Кассовые операции", "e3": "Статистика банка", "a1": "Управление пользователями", "a2": "Журнал аудита"}
    for k, v in uc.items():
        u.node(k, v, shape="ellipse", style="filled", fillcolor="#eef3ff")
    for k in ("c1", "c2", "c3", "c4", "c5"):
        u.edge("client", k)
    for k in ("e1", "e2", "e3"):
        u.edge("employee", k)
    for k in ("a1", "a2"):
        u.edge("admin", k)
    u.edge("admin", "e3")
    u.render("usecases", directory=str(DOCS), cleanup=True)


if __name__ == "__main__":
    build_openapi()
    build_postman()
    build_diagrams()
    print("docs generated in", DOCS)
