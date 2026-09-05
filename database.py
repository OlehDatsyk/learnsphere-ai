"""
LearnSphere AI - Database setup
Uses SQLite locally by default. Honours DATABASE_URL for Postgres in production
(e.g. Render). Falls back to SQLite automatically if DATABASE_URL is not set.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from config import settings

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SQLITE_PATH = os.path.join(BASE_DIR, "learnsphere.db")

if settings.DATABASE_URL:
    DATABASE_URL = settings.DATABASE_URL
    # Render/Heroku sometimes provide postgres:// - SQLAlchemy needs postgresql://
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    connect_args = {}
else:
    DATABASE_URL = f"sqlite:///{SQLITE_PATH}"
    connect_args = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    import models  # noqa: F401  (ensure models are registered on Base)
    Base.metadata.create_all(bind=engine)
