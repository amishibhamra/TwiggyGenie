import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, DeclarativeBase


# Project root directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Local database location
DB_PATH = BASE_DIR / "data" / "twiggy_genie.db"

# Ensure the data directory exists
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Support local and deployment databases
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{DB_PATH.as_posix()}"
)

IS_SQLITE = DATABASE_URL.startswith("sqlite")

# Create database engine
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
    if IS_SQLITE else {},
    pool_pre_ping=True
)

# Enable foreign key enforcement for SQLite
if IS_SQLITE:
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# Database session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# Base class for database models
class Base(DeclarativeBase):
    pass


# Database session dependency
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()