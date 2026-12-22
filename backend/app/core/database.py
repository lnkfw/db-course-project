from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import settings


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True
)


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)


def set_actor(db: Session, uid: int) -> None:
    """Передать ID пользователя триггерам только на время текущей транзакции."""
    db.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(uid)})


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as db:
        yield db