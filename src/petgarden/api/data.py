"""数据导出/导入路由。导出落 data/exports/（U 盘内），不走浏览器下载目录。"""

import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from petgarden.deps import get_db
from petgarden.errors import AppError
from petgarden.schemas import ImportIn
from petgarden.services import snapshots
from petgarden.services.backup import (
    MAX_IMPORT_BYTES,
    import_backup,
    validate_backup,
    write_export_file,
    write_pre_import_backup,
)

router = APIRouter(prefix="/api", tags=["data"])


@router.get("/export")
def export_data(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    path, payload = write_export_file(db, request.app.state.settings.exports_dir)
    from petgarden.db import set_setting, utcnow

    set_setting(db, "last_export_at", utcnow())
    db.flush()
    return JSONResponse(
        payload,
        headers={
            "Content-Disposition": f'attachment; filename="{path.name}"',
            "X-Export-Filename": path.name,
        },
    )


@router.post("/import")
def import_data(
    body: ImportIn, request: Request, db: Session = Depends(get_db)
) -> dict:
    if body.confirm != "REPLACE":
        raise AppError(
            400, "IMPORT_CONFIRM_REQUIRED", "请输入 REPLACE 以确认替换全部数据。"
        )
    raw = json.dumps(body.backup, ensure_ascii=False)
    if len(raw.encode("utf-8")) > MAX_IMPORT_BYTES:
        raise AppError(422, "IMPORT_INVALID", "备份文件超过 5MB 限制。")
    payload = validate_backup(body.backup)
    settings = request.app.state.settings
    # 导入前双份留底：JSON（兼容旧习惯）+ 数据库快照
    write_pre_import_backup(db, settings.backups_dir)
    db.commit()
    snapshots.create_snapshot(settings.db_path, settings.backups_dir, "pre-import")
    counts = import_backup(db, payload)
    return {"ok": True, "counts": counts}
