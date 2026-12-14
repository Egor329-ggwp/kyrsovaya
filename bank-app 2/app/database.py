"""Подключение к БД и фабрика сессий SQLAlchemy."""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .config import settings

_connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=True)


def get_db():
    """Зависимость FastAPI: одна сессия на запрос, закрывается в конце."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
