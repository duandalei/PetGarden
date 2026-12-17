"""启动期数据自检：完整性检查、旧库接管迁移、损坏恢复、自动备份（设计 §3.5、§4）。

旧数据零丢失原则：
- 迁移前强制快照备份；迁移失败自动还原备份并以教师文案报错，不进半迁移状态。
- 旧库（已有表、无 alembic_version）先 stamp 基线再 upgrade，数据一行不动。
- 主库损坏时损坏文件改名保留，绝不直接删除；无完好备份则报错停机，不建空库冒充。
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

from petgarden.config import Settings
from petgarden.errors import PortableError, teacher_message
from petgarden.services import snapshots

logger = logging.getLogger("petgarden.database")

BASELINE_REVISION = "0001_baseline"
EXPECTED_TABLES = {"settings", "classes", "students", "pet_progress", "score_events"}


@dataclass
class PrepareResult:
    notice: str | None = None
    recovered_from_backup: bool = False
    migrated: bool = False
    adopted_legacy: bool = False


def _alembic_config(settings: Settings) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(settings.migrations_dir))
    cfg.attributes["db_path"] = settings.db_path.as_posix()
    return cfg


def _table_names(db_path: Path) -> set[str]:
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return {r[0] for r in rows}
    finally:
        conn.close()


def _current_revision(settings: Settings) -> str | None:
    engine = create_engine(f"sqlite:///{settings.db_path.as_posix()}")
    try:
        with engine.connect() as conn:
            return MigrationContext.configure(conn).get_current_revision()
    finally:
        engine.dispose()


def _head_revision(settings: Settings) -> str | None:
    return ScriptDirectory.from_config(_alembic_config(settings)).get_current_head()


def _restore_file(backup: Path, db_path: Path) -> None:
    """用备份快照替换主库（先写临时名校验，再原子替换）。"""
    tmp = db_path.with_suffix(".db.restore-tmp")
    src = sqlite3.connect(f"file:{backup.as_posix()}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(str(tmp))
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    if not snapshots.quick_check(tmp):
        tmp.unlink(missing_ok=True)
        raise PortableError("DATA_CORRUPT", teacher_message("DATA_CORRUPT"))
    tmp.replace(db_path)
    # 清理可能残留的 WAL 附属文件，避免旧日志污染新库
    for suffix in ("-wal", "-shm", "-journal"):
        Path(str(db_path) + suffix).unlink(missing_ok=True)


def recover_corrupt_database(settings: Settings) -> bool:
    """主库损坏时尝试从最近完好备份恢复。成功返回 True，无备份返回 False。"""
    db_path = settings.db_path
    backup = snapshots.latest_valid_backup(settings.backups_dir)
    if backup is None:
        return False
    corrupt_name = f"petgarden.corrupt-{snapshots._stamp()}.db"
    corrupt_path = settings.data_dir / corrupt_name
    if db_path.exists():
        db_path.replace(corrupt_path)
        for suffix in ("-wal", "-shm", "-journal"):
            side = Path(str(db_path) + suffix)
            if side.exists():
                side.replace(Path(str(corrupt_path) + suffix))
    _restore_file(backup, db_path)
    logger.warning("database recovered from backup %s; corrupt kept as %s", backup.name, corrupt_name)
    return True


def run_migrations(settings: Settings) -> PrepareResult:
    """执行 schema 迁移（含旧库接管）。调用方保证主库完整性已通过或不存在。"""
    result = PrepareResult()
    db_path = settings.db_path
    exists = db_path.is_file() and db_path.stat().st_size > 0
    tables = _table_names(db_path) if exists else set()
    cfg = _alembic_config(settings)
    head = _head_revision(settings)

    if exists and tables and "alembic_version" not in tables:
        # 旧版库接管：先备份，再 stamp 基线，数据不动
        if not EXPECTED_TABLES.issubset(tables):
            raise PortableError("DATA_CORRUPT", teacher_message("DATA_CORRUPT"))
        snapshots.create_snapshot(db_path, settings.backups_dir, "pre-migrate")
        command.stamp(cfg, BASELINE_REVISION)
        result.adopted_legacy = True
        logger.info("legacy database adopted at baseline %s", BASELINE_REVISION)

    current = _current_revision(settings) if exists else None
    if current == head and exists:
        return result

    backup: Path | None = None
    if exists and tables:
        backup = snapshots.create_snapshot(db_path, settings.backups_dir, "pre-migrate")
    try:
        command.upgrade(cfg, "head")
    except Exception as exc:
        logger.exception("migration failed")
        if backup is not None:
            _restore_file(backup, db_path)
            logger.warning("database restored from pre-migrate backup %s", backup.name)
        raise PortableError("DATA_CORRUPT", teacher_message("DATA_CORRUPT")) from exc
    result.migrated = True
    logger.info("database migrated to %s", head)
    return result


def prepare_database(settings: Settings) -> PrepareResult:
    """启动自检全流程：目录 → 完整性/恢复 → 迁移 → 每日/每周自动备份。"""
    settings.ensure_dirs()
    result = PrepareResult()
    db_path = settings.db_path

    if db_path.is_file() and db_path.stat().st_size > 0 and not snapshots.quick_check(db_path):
        logger.error("integrity check failed: %s", snapshots.integrity_detail(db_path))
        if recover_corrupt_database(settings):
            result.recovered_from_backup = True
            result.notice = "数据文件出了点问题，已经自动恢复到最近一次备份，可以放心上课。"
        else:
            raise PortableError("DATA_CORRUPT", teacher_message("DATA_CORRUPT"))

    migration = run_migrations(settings)
    result.migrated = migration.migrated
    result.adopted_legacy = migration.adopted_legacy

    # 自动备份失败不阻塞上课
    try:
        snapshots.maybe_daily_backup(db_path, settings.backups_dir)
        snapshots.maybe_weekly_backup(db_path, settings.backups_dir)
    except Exception:
        logger.exception("auto backup failed (non-fatal)")
    return result
