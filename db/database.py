from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from pathlib import Path

# ===============================
# مسیر دیتابیس
# ===============================
BASE_DIR = Path(__file__).resolve().parent.parent  # مسیر اصلی پروژه
DB_PATH = BASE_DIR / "db" / "2fun.db"

DB_URL = f"sqlite:///{DB_PATH}"  # URL SQLAlchemy برای SQLite

# ===============================
# Engine و Session
# ===============================
engine = create_engine(
    DB_URL,
    connect_args={"check_same_thread": False},  # فقط برای SQLite
    echo=False,  # True برای debug SQL
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

# ===============================
# Base برای مدل‌ها
# ===============================
Base = declarative_base()

def get_engine():
    """Return the authoritative central SQLAlchemy Engine."""
    return engine


def get_session():
    """
    Create a new Session from the central SessionLocal factory.

    The caller owns transaction decisions and must close the Session.
    """
    return SessionLocal()



def _managed_storage_connection():
    """
    Acquire a pooled SQLite connection lease for authorized
    internal storage components such as FounderStore.

    The caller must close the returned proxy to return it to
    the central Engine pool.
    """
    if engine.dialect.name != "sqlite":
        raise RuntimeError("SQLite storage connection requested from non-SQLite Engine")

    return engine.raw_connection()


def _managed_sqlite_connection():
    """
    Acquire an internal pooled SQLite connection lease.

    Authorized internal consumers must call close() on the returned
    proxy to return the connection to the central Engine pool.
    """
    if engine.dialect.name != "sqlite":
        raise RuntimeError("SQLite connection requested from non-SQLite Engine")

    return engine.raw_connection()


@contextmanager
def session_scope():
    """
    Provide a managed database Session.

    Commit on success, rollback on failure, and always close
    the Session. Native Ledger transactions remain separate.
    """
    session = get_session()

    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def transaction():
    """
    Provide a managed SQLAlchemy Connection transaction.

    Commit on success, rollback on failure, and release the
    Connection to the central Engine pool.
    Native Ledger transactions remain independently managed.
    """
    with get_engine().begin() as connection:
        yield connection



def dispose_engine():
    """
    Dispose resources held by the authoritative central Engine.

    This does not delete the database file or its stored data.
    """
    get_engine().dispose()
