"""数据库快照备份/轮换/恢复（设计 §4.4、§4.5）。

快照用 SQLite Online Backup API 生成一致副本，先写临时名、校验通过后原子改名。
轮换：auto+exit 合并保留 7 份，weekly 保留 4 份，pre-* 保留 5 份。
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import date, datetime
from pathlib import Path

logger = logging.getLogger("petgarden.snapshots")

KEEP_AUTO_EXIT = 7
KEEP_WEEKLY = 4
KEEP_PRE = 5


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def quick_check(db_path: Path) -> bool:
    """SQLite quick_check；文件不存在/非数据库返回 False。"""
    if not db_path.is_file() or db_path.stat().st_size == 0:
        return False
    try:
        conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
        try:
            row = conn.execute("PRAGMA quick_check").fetchone()
            return bool(row) and row[0] == "ok"
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def integrity_detail(db_path: Path) -> str:
    try:
        conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
        try:
            row = conn.execute("PRAGMA integrity_check").fetchone()
            return str(row[0]) if row else "unknown"
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return str(exc)


def create_snapshot(db_path: Path, backups_dir: Path, prefix: str) -> Path | None:
    """生成一份校验通过的快照；源库不存在或校验失败返回 None。"""
    if not db_path.is_file():
        return None
    backups_dir.mkdir(parents=True, exist_ok=True)
    final = backups_dir / f"{prefix}-{_stamp()}.db"
    # 同秒多次备份时避免覆盖
    counter = 1
    while final.exists():
        final = backups_dir / f"{prefix}-{_stamp()}-{counter}.db"
        counter += 1
    tmp = final.with_suffix(".db.tmp")
    try:
        src = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
        try:
            dst = sqlite3.connect(str(tmp))
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
    except sqlite3.Error:
        logger.exception("snapshot failed prefix=%s", prefix)
        tmp.unlink(missing_ok=True)
        return None
    if not quick_check(tmp):
        logger.error("snapshot quick_check failed prefix=%s", prefix)
        tmp.unlink(missing_ok=True)
        return None
    tmp.replace(final)
    logger.info("snapshot created %s", final.name)
    rotate_backups(backups_dir)
    return final


def _group_of(name: str) -> str:
    if name.startswith(("auto-", "exit-", "manual-")):
        return "auto"
    if name.startswith("weekly-"):
        return "weekly"
    if name.startswith("pre-"):
        return "pre"
    return "other"


def list_backup_files(backups_dir: Path) -> list[Path]:
    if not backups_dir.is_dir():
        return []
    files = [p for p in backups_dir.glob("*.db") if p.is_file()]
    return sorted(files, key=lambda p: (p.stat().st_mtime, p.name), reverse=True)


def rotate_backups(backups_dir: Path) -> None:
    limits = {"auto": KEEP_AUTO_EXIT, "weekly": KEEP_WEEKLY, "pre": KEEP_PRE}
    groups: dict[str, list[Path]] = {}
    for path in list_backup_files(backups_dir):
        groups.setdefault(_group_of(path.name), []).append(path)
    for group, limit in limits.items():
        files = groups.get(group, [])
        # 至少保留一份校验通过的备份：若保留集内无完好备份，向后多留一份完好的
        keep = files[:limit]
        if keep and not any(quick_check(p) for p in keep):
            for extra in files[limit:]:
                if quick_check(extra):
                    keep.append(extra)
                    break
        for path in files:
            if path not in keep:
                try:
                    path.unlink()
                    logger.info("snapshot rotated out %s", path.name)
                except OSError:
                    pass


def backup_metadata(path: Path) -> dict:
    valid = quick_check(path)
    classes = students = None
    if valid:
        try:
            conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
            try:
                classes = conn.execute("SELECT COUNT(*) FROM classes").fetchone()[0]
                students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
            finally:
                conn.close()
        except sqlite3.Error:
            valid = False
    return {
        "filename": path.name,
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "modified_at": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")
        if path.exists()
        else None,
        "valid": valid,
        "class_count": classes,
        "student_count": students,
    }


def list_backups(backups_dir: Path) -> list[dict]:
    return [backup_metadata(p) for p in list_backup_files(backups_dir)]


def latest_valid_backup(backups_dir: Path) -> Path | None:
    for path in list_backup_files(backups_dir):
        if quick_check(path):
            return path
    return None


def maybe_daily_backup(db_path: Path, backups_dir: Path, today: date | None = None) -> Path | None:
    today = today or date.today()
    marker = f"auto-{today:%Y%m%d}"
    if any(p.name.startswith(marker) for p in list_backup_files(backups_dir)):
        return None
    return create_snapshot(db_path, backups_dir, "auto")


def maybe_weekly_backup(db_path: Path, backups_dir: Path, today: date | None = None) -> Path | None:
    today = today or date.today()
    if today.weekday() != 0:  # 周一
        return None
    iso = today.isocalendar()
    marker = f"weekly-{iso.year}W{iso.week:02d}"
    if any(p.name.startswith(marker) for p in list_backup_files(backups_dir)):
        return None
    # 周备文件名带周标记，便于判重
    created = create_snapshot(db_path, backups_dir, "weekly")
    if created is not None:
        renamed = backups_dir / f"{marker}-{created.name.removeprefix('weekly-')}"
        created.replace(renamed)
        return renamed
    return None
