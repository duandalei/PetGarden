"""设置路由。界面偏好存数据库 settings，随 U 盘走（不用 localStorage）。"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from petgarden.db import get_setting, set_setting
from petgarden.deps import get_db
from petgarden.models import Setting
from petgarden.schemas import SettingsPatch

router = APIRouter(prefix="/api/settings", tags=["settings"])

SORT_KEY_PREFIX = "sort_class_"


def _settings_payload(request: Request, db: Session) -> dict:
    settings = request.app.state.settings
    last_class_raw = get_setting(db, "last_class_id")
    class_sorts = {
        row.key.removeprefix(SORT_KEY_PREFIX): row.value
        for row in db.scalars(select(Setting).where(Setting.key.like(f"{SORT_KEY_PREFIX}%")))
    }
    from datetime import UTC, datetime, timedelta

    last_export = get_setting(db, "last_export_at")
    dismissed_until = get_setting(db, "backup_reminder_dismissed_until")
    now = datetime.now(UTC)
    reminder_due = True
    if last_export:
        try:
            exported = datetime.strptime(last_export, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
            reminder_due = now - exported > timedelta(days=7)
        except ValueError:
            reminder_due = True
    if dismissed_until and dismissed_until > now.strftime("%Y-%m-%dT%H:%M:%SZ"):
        reminder_due = False
    return {
        "backup_reminder_due": reminder_due,
        "last_export_at": last_export,
        "motion_pref": get_setting(db, "motion_pref", "system"),
        "display_sort": get_setting(db, "display_sort", "seat"),
        "last_class_id": int(last_class_raw) if last_class_raw and last_class_raw.isdigit() else None,
        "class_sorts": class_sorts,
        "version": settings.version,
        "build_time": settings.build_time,
        "portable": settings.portable,
        # 教师语言，不暴露盘符绝对路径
        "data_location": "数据保存在 U 盘 PetGarden 文件夹的 data 里，拔盘带走。"
        if settings.portable
        else "数据保存在本机项目 data 文件夹里。",
        "startup_notice": settings.startup_notice,
    }


@router.get("")
def get_settings(
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    return _settings_payload(request, db)


@router.patch("")
def patch_settings(
    body: SettingsPatch,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    if body.motion_pref is not None:
        set_setting(db, "motion_pref", body.motion_pref)
    if body.display_sort is not None:
        set_setting(db, "display_sort", body.display_sort)
    if body.last_class_id is not None:
        set_setting(db, "last_class_id", str(body.last_class_id))
    if body.backup_reminder_dismissed_until is not None:
        set_setting(db, "backup_reminder_dismissed_until", body.backup_reminder_dismissed_until)
    if body.class_sort is not None:
        set_setting(db, f"{SORT_KEY_PREFIX}{body.class_sort.class_id}", body.class_sort.sort)
    db.flush()
    return _settings_payload(request, db)
