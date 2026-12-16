"""DB 연결. 알리미 app/databases/connection.py 를 가져와 SQLite(로컬·테스트) 분기를 추가했다."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from ..core.config import settings

DATABASE_URL = settings.DATABASE_URL
IS_SQLITE = DATABASE_URL.startswith("sqlite")

if IS_SQLITE:
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=1800)


def enable_sqlite_foreign_keys(target_engine) -> None:
    """SQLite 는 기본으로 외래키를 검사하지 않는다. Postgres 와 같은 동작을 하도록 켠다."""

    @event.listens_for(target_engine, "connect")
    def _set_pragma(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


if IS_SQLITE:
    enable_sqlite_foreign_keys(engine)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """요청마다 세션 하나. 커밋하지 않고 끝나면 변경은 버려진다(롤백)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
