from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import create_engine
from sqlalchemy.event import listens_for
from sqlalchemy.orm import Session, sessionmaker

from petgarden.models import Setting

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy.engine import Engine

DEFAULT_SETTINGS: dict[str, str] = {
    "teacher_name": "老师",
    "motion_pref": "system",
    "display_sort": "seat",
}


def utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def create_engine_for(db_path: Path) -> Engine:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _record) -> None:  # noqa: ANN001, ANN202
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        # U 盘便携取舍（设计 §4.3）：DELETE 单文件 + FULL 真刷盘，
        # 拔盘/断电最多丢正在点的这一下，不产生 -wal/-shm 附属文件。
        cursor.execute("PRAGMA journal_mode = DELETE")
        cursor.execute("PRAGMA synchronous = FULL")
        cursor.execute("PRAGMA busy_timeout = 5000")
        cursor.close()

    return engine


def seed_defaults(engine: Engine) -> None:
    """写入默认设置（schema 由 Alembic 迁移负责，见 services/database.py）。"""
    with Session(engine) as db:
        for key, value in DEFAULT_SETTINGS.items():
            if db.get(Setting, key) is None:
                db.add(Setting(key=key, value=value, updated_at=utcnow()))
        if db.get(Setting, "created_at") is None:
            db.add(Setting(key="created_at", value=utcnow(), updated_at=utcnow()))
        db.commit()


def get_setting(db: Session, key: str, default: str | None = None) -> str | None:
    row = db.get(Setting, key)
    return row.value if row is not None else default


def set_setting(db: Session, key: str, value: str) -> None:
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value=value, updated_at=utcnow()))
    else:
        row.value = value
        row.updated_at = utcnow()


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
