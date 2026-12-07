"""Database engine, session factory, and transaction helpers."""

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.core.config import settings


def _is_sqlite(url: str) -> bool:
    return url.startswith("sqlite")


def build_engine(database_url: str):
    """Build a SQLAlchemy engine configured for SQLite or PostgreSQL."""
    is_sqlite = _is_sqlite(database_url)
    connect_args = (
        {"check_same_thread": False, "timeout": 15}
        if is_sqlite
        else {"prepare_threshold": None}
    )
    engine_kwargs = {
        "connect_args": connect_args,
        "pool_pre_ping": True,
    }
    if not is_sqlite:
        engine_kwargs["pool_recycle"] = 300
    eng = create_engine(database_url, **engine_kwargs)
    if _is_sqlite(database_url):

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()

    return eng


engine = build_engine(settings.DATABASE_URL)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def get_db():
    """Yield a database session per request and ensure closure."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def acquire_write_lock(db: Session) -> None:
    """Acquire an immediate write transaction on SQLite to serialize reservations.

    Must be called before reading rows that will be updated within the same
    transaction. On PostgreSQL, callers should additionally use `.with_for_update()`.
    """
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "sqlite":
        if db.in_transaction():
            db.rollback()
        db.execute(text("BEGIN IMMEDIATE"))
