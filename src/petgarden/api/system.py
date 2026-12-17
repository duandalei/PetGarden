"""系统路由：安全退出、自动备份列表/手动备份/恢复、导出到 U 盘。

恢复流程（设计 §4.5）：校验备份 → 恢复前快照当前库 → 替换主库 →
完整性检查 → 迁移到当前 schema → 重建 engine。损坏/失败不丢当前数据。
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from petgarden.db import create_engine_for, make_session_factory, seed_defaults
from petgarden.deps import get_db
from petgarden.errors import AppError
from petgarden.schemas import RestoreIn
from petgarden.services import snapshots
from petgarden.services.backup import write_export_file
from petgarden.services.database import _restore_file, run_migrations

logger = logging.getLogger("petgarden.system")

router = APIRouter(prefix="/api/system", tags=["system"])


@router.post("/shutdown")
def shutdown(request: Request) -> dict:
    """安全退出：响应发出后由启动器收尾（停服务、备份、刷盘、关窗口）。"""
    callback = getattr(request.app.state, "shutdown_callback", None)
    if callback is None:
        return {"ok": True, "managed": False, "message": "开发模式：请手动停止服务。"}
    threading.Timer(0.3, callback).start()
    return {"ok": True, "managed": True}


@router.get("/backups")
def backups(request: Request) -> dict:
    settings = request.app.state.settings
    return {"backups": snapshots.list_backups(settings.backups_dir)}


@router.post("/backups")
def create_backup(request: Request) -> dict:
    settings = request.app.state.settings
    path = snapshots.create_snapshot(settings.db_path, settings.backups_dir, "manual")
    if path is None:
        raise AppError(500, "BACKUP_FAILED", "备份没能完成，请检查 U 盘空间后重试。")
    return {"ok": True, "backup": snapshots.backup_metadata(path)}


@router.post("/export")
def export_to_usb(request: Request, db: Session = Depends(get_db)) -> dict:
    settings = request.app.state.settings
    path, _payload = write_export_file(db, settings.exports_dir)
    from petgarden.db import set_setting, utcnow

    set_setting(db, "last_export_at", utcnow())
    db.flush()
    return {
        "ok": True,
        "filename": path.name,
        "location": "已保存到 U 盘 data 文件夹的 exports 里。文件包含学生姓名，请妥善保管。",
    }


@router.post("/restore")
def restore(body: RestoreIn, request: Request) -> dict:
    settings = request.app.state.settings
    filename = Path(body.filename).name  # 只接受文件名，防路径穿越
    backup = settings.backups_dir / filename
    if not backup.is_file() or backup.suffix != ".db":
        raise AppError(404, "BACKUP_NOT_FOUND", "找不到这份备份。")
    if not snapshots.quick_check(backup):
        raise AppError(422, "BACKUP_INVALID", "这份备份已损坏，不能恢复，请选另一份。")

    # 恢复前快照当前库（哪怕当前库有问题也先留底）
    snapshots.create_snapshot(settings.db_path, settings.backups_dir, "pre-restore")

    engine = request.app.state.engine
    engine.dispose()
    try:
        _restore_file(backup, settings.db_path)
        run_migrations(settings)
    except Exception as exc:
        logger.exception("restore failed")
        raise AppError(500, "RESTORE_FAILED", "恢复没能完成，当前数据已保留，请重试或联系开发者。") from exc
    new_engine = create_engine_for(settings.db_path)
    seed_defaults(new_engine)
    request.app.state.engine = new_engine
    request.app.state.session_factory = make_session_factory(new_engine)
    logger.info("database restored from %s", filename)
    return {"ok": True, "restored_from": filename}


@router.get("/logs")
def recent_logs(request: Request, lines: int = 200) -> dict:
    """设置页查看最近日志（日志不记学生姓名与积分明细）。"""
    settings = request.app.state.settings
    log_files = sorted(settings.logs_dir.glob("petgarden-*.log"), reverse=True)
    content: list[str] = []
    for path in log_files[:2]:
        try:
            content = path.read_text(encoding="utf-8", errors="replace").splitlines() + content
        except OSError:
            continue
    return {"lines": content[-max(1, min(lines, 500)):]}


@router.post("/diagnostics")
def export_diagnostics(request: Request, db: Session = Depends(get_db)) -> dict:
    """一键导出诊断包到 data/exports/：版本/计数/备份清单/最近日志，
    不含学生姓名、积分明细等隐私。"""
    import json
    import platform

    from sqlalchemy import func, select

    from petgarden.db import utcnow
    from petgarden.models import Class, ScoreEvent, Student

    settings = request.app.state.settings
    settings.exports_dir.mkdir(parents=True, exist_ok=True)
    logs = recent_logs(request, lines=300)["lines"]
    payload = {
        "generated_at": utcnow(),
        "version": settings.version,
        "build_time": settings.build_time,
        "portable": settings.portable,
        "platform": platform.platform(),
        "counts": {
            "classes": int(db.scalar(select(func.count(Class.id))) or 0),
            "students": int(db.scalar(select(func.count(Student.id))) or 0),
            "score_events": int(db.scalar(select(func.count(ScoreEvent.id))) or 0),
        },
        "backups": snapshots.list_backups(settings.backups_dir),
        "recent_logs": logs,
    }
    stamp = utcnow().replace(":", "").replace("-", "").replace("T", "-").rstrip("Z")
    path = settings.exports_dir / f"petgarden-diagnostics-{stamp}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "filename": path.name,
        "location": "已保存到 U 盘 data 文件夹的 exports 里。诊断包不含学生姓名和积分明细，可以发给开发者排查。",
    }
