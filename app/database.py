from collections.abc import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


database_url = get_settings().database_url
engine = create_engine(
    database_url,
    pool_pre_ping=True,
    connect_args={"check_same_thread": False} if database_url.startswith("sqlite") else {},
)

if database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        # PostgreSQL connections authenticate with the server-side project role,
        # then downgrade to a role that cannot bypass tenant RLS. SET ROLE remains
        # active on the pooled connection; the per-request tenant value is reset.
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SET ROLE foregrid_app"))
            db.execute(text("SELECT set_config('app.current_organization_id', '', false)"))
        yield db
    finally:
        db.close()
