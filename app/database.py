"""
Database Configuration & Session Management
-------------------------------------------
Configures the SQLAlchemy engine, session factory, and declarative base.
Defaults to a local SQLite database (`data/gamedeal.db`), while supporting
seamless migration to PostgreSQL via the `DATABASE_URL` environment variable.
"""

import os
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# Ensure the data directory exists for the local SQLite database file
Path("data").mkdir(parents=True, exist_ok=True)

# Defaults to local SQLite; switching to PostgreSQL only requires changing DATABASE_URL
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/gamedeal.db")

# SQLite requires `check_same_thread=False` when shared across FastAPI worker threads
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

# Create the core SQLAlchemy engine and a per-request session factory
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Provide a scoped database session per API request and close it safely."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()