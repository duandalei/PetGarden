"""数据导出/导入服务。"""

import json
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from petgarden.db import get_setting, set_setting, utcnow
from petgarden.domain.ecology import TEMPLATES_BY_ID
from petgarden.errors import AppError
from petgarden.models import (
    Class,
    GardenElement,
    Group,
    Honor,
    PetInstance,
    PetProgress,
    ScoreEvent,
    Student,
    WeeklyEvent,
)

EXPORT_FORMAT = "petgarden-backup"
EXPORT_VERSION = 3  # P2/P3 增加小组/周事件/花园/荣誉/归档；导入兼容 v1/v2
MAX_IMPORT_BYTES = 5 * 1024 * 1024

_SETTINGS_KEYS = ("motion_pref", "display_sort", "last_class_id")
SPECIES = {"cat", "dog", "rabbit", "panda", "fox", "dragon"}


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def build_export(db: Session) -> dict:
    classes = db.scalars(select(Class).order_by(Class.id)).all()
    students = db.scalars(select(Student).order_by(Student.id)).all()
    progress = db.scalars(select(PetProgress)).all()
    events = db.scalars(select(ScoreEvent).order_by(ScoreEvent.id)).all()
    instances = db.scalars(select(PetInstance).order_by(PetInstance.id)).all()
    groups = db.scalars(select(Group).order_by(Group.id)).all()
    weekly_events = db.scalars(select(WeeklyEvent).order_by(WeeklyEvent.id)).all()
    garden = db.scalars(select(GardenElement).order_by(GardenElement.id)).all()
    honors = db.scalars(select(Honor).order_by(Honor.id)).all()
    return {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "exported_at": utcnow(),
        "settings": {key: get_setting(db, key, "") for key in _SETTINGS_KEYS},
        "classes": [
            {
                "id": c.id,
                "name": c.name,
                "grade": c.grade,
                "color": c.color,
                "sort_order": c.sort_order,
                "archived_at": c.archived_at,
                "created_at": c.created_at,
                "updated_at": c.updated_at,
            }
            for c in classes
        ],
        "students": [
            {
                "id": s.id,
                "class_id": s.class_id,
                "name": s.name,
                "student_no": s.student_no,
                "seat_no": s.seat_no,
                "score": s.score,
                "species": s.species,
                "is_present": s.is_present,
                "last_picked_at": s.last_picked_at,
                "group_id": s.group_id,
                "seat_row": s.seat_row,
                "seat_col": s.seat_col,
                "created_at": s.created_at,
                "updated_at": s.updated_at,
            }
            for s in students
        ],
        "pet_progress": [
            {
                "student_id": p.student_id,
                "species": p.species,
                "best_level": p.best_level,
                "first_reached_at": p.first_reached_at,
                "last_reached_at": p.last_reached_at,
            }
            for p in progress
        ],
        "score_events": [
            {
                "id": e.id,
                "class_id": e.class_id,
                "student_id": e.student_id,
                "delta": e.delta,
                "score_before": e.score_before,
                "score_after": e.score_after,
                "reason": e.reason,
                "created_at": e.created_at,
                "undone_at": e.undone_at,
                "growth_gain": e.growth_gain,
                "pet_instance_id": e.pet_instance_id,
            }
            for e in events
        ],
        "groups": [
            {
                "id": g.id,
                "class_id": g.class_id,
                "name": g.name,
                "color": g.color,
                "sort_order": g.sort_order,
                "created_at": g.created_at,
                "updated_at": g.updated_at,
            }
            for g in groups
        ],
        "weekly_events": [
            {
                "id": w.id,
                "class_id": w.class_id,
                "week_start": w.week_start,
                "template_id": w.template_id,
                "swaps_used": w.swaps_used,
                "disabled": w.disabled,
                "completed_at": w.completed_at,
                "created_at": w.created_at,
                "updated_at": w.updated_at,
            }
            for w in weekly_events
        ],
        "garden_elements": [
            {
                "id": g.id,
                "class_id": g.class_id,
                "element_key": g.element_key,
                "level": g.level,
                "updated_at": g.updated_at,
            }
            for g in garden
        ],
        "honors": [
            {
                "id": h.id,
                "class_id": h.class_id,
                "student_id": h.student_id,
                "week_start": h.week_start,
                "category": h.category,
                "title": h.title,
                "created_at": h.created_at,
            }
            for h in honors
        ],
        "pet_instances": [
            {
                "id": i.id,
                "student_id": i.student_id,
                "species": i.species,
                "name": i.name,
                "status": i.status,
                "growth": i.growth,
                "best_level": i.best_level,
                "created_at": i.created_at,
                "graduated_at": i.graduated_at,
            }
            for i in instances
        ],
    }


def validate_backup(payload: object) -> dict:
    def invalid(msg: str) -> AppError:
        return AppError(422, "IMPORT_INVALID", msg)

    if not isinstance(payload, dict):
        raise invalid("备份文件格式不正确。")
    if payload.get("format") != EXPORT_FORMAT:
        raise invalid("不是 PetGarden 的备份文件。")
    if payload.get("version") not in (1, 2, EXPORT_VERSION):
        raise invalid("备份版本不兼容。")
    if payload.get("version") in (2, 3) and not isinstance(payload.get("pet_instances"), list):
        raise invalid("备份缺少 pet_instances 数据。")
    if payload.get("version") == 3:
        for key in ("groups", "weekly_events", "garden_elements", "honors"):
            if not isinstance(payload.get(key), list):
                raise invalid(f"备份缺少 {key} 数据。")
    for key in ("classes", "students", "pet_progress", "score_events"):
        if not isinstance(payload.get(key), list):
            raise invalid(f"备份缺少 {key} 数据。")
    settings = payload.get("settings")
    if settings is not None:
        if not isinstance(settings, dict):
            raise invalid("设置数据格式不正确。")
        if settings.get("motion_pref") not in (None, "", "system", "reduced"):
            raise invalid("设置数据不合法。")
        if settings.get("display_sort") not in (None, "", "seat", "score"):  # score 旧备份兼容
            raise invalid("设置数据不合法。")
    class_ids: set[int] = set()
    for c in payload["classes"]:
        if (
            not isinstance(c, dict)
            or not _is_int(c.get("id"))
            or not isinstance(c.get("name"), str)
            or not c["name"].strip()
            or len(c["name"]) > 30
        ):
            raise invalid("班级数据不完整。")
        if c["id"] in class_ids:
            raise invalid("班级编号重复。")
        class_ids.add(c["id"])
    student_ids: set[int] = set()
    seen_student_no: set[tuple[int, str]] = set()
    for s in payload["students"]:
        if (
            not isinstance(s, dict)
            or not _is_int(s.get("id"))
            or s.get("class_id") not in class_ids
            or not isinstance(s.get("name"), str)
            or not s["name"].strip()
            or len(s["name"]) > 20
        ):
            raise invalid("学生数据不完整或班级缺失。")
        if s["id"] in student_ids:
            raise invalid("学生编号重复。")
        student_ids.add(s["id"])
        if not _is_int(s.get("score")) or not 0 <= s["score"] <= 100:
            raise invalid("学生积分超出范围。")
        if s.get("species") not in SPECIES:
            raise invalid("学生宠物种类不合法。")
        if s.get("is_present", 1) not in (0, 1, True, False):
            raise invalid("学生出勤状态不合法。")
        if s.get("group_id") is not None and not _is_int(s.get("group_id")):
            raise invalid("学生小组编号不合法。")
        for field in ("seat_no", "seat_row", "seat_col"):
            if s.get(field) is not None and not _is_int(s.get(field)):
                raise invalid("学生座位数据不合法。")
        student_no = s.get("student_no")
        if student_no:
            key = (s["class_id"], str(student_no))
            if key in seen_student_no:
                raise invalid("同一班级学号重复。")
            seen_student_no.add(key)
    seen_progress: set[tuple[int, str]] = set()
    for p in payload["pet_progress"]:
        if not isinstance(p, dict) or p.get("student_id") not in student_ids:
            raise invalid("宠物进度数据引用了不存在的学生。")
        if p.get("species") not in SPECIES:
            raise invalid("宠物进度种类不合法。")
        if not _is_int(p.get("best_level")) or not 1 <= p["best_level"] <= 5:
            raise invalid("宠物进度等级超出范围。")
        key = (p["student_id"], p["species"])
        if key in seen_progress:
            raise invalid("宠物进度数据重复。")
        seen_progress.add(key)
    event_ids: set[int] = set()
    for e in payload["score_events"]:
        if (
            not isinstance(e, dict)
            or not _is_int(e.get("id"))
            or e.get("student_id") not in student_ids
            or e.get("class_id") not in class_ids
        ):
            raise invalid("积分事件数据不完整。")
        if e["id"] in event_ids:
            raise invalid("积分事件编号重复。")
        event_ids.add(e["id"])
        delta = e.get("delta")
        if not _is_int(delta) or delta == 0 or not -5 <= delta <= 5:
            raise invalid("积分事件分值超出范围。")
        for field in ("score_before", "score_after"):
            if not _is_int(e.get(field)) or not -1_000_000 <= e[field] <= 1_000_000:
                raise invalid("积分事件分数超出范围。")
        if e.get("pet_instance_id") is not None and not _is_int(e.get("pet_instance_id")):
            raise invalid("积分事件宠物实例不合法。")
    instance_ids: set[int] = set()
    for i in payload.get("pet_instances") or []:
        if (
            not isinstance(i, dict)
            or not _is_int(i.get("id"))
            or i.get("student_id") not in student_ids
            or i.get("species") not in SPECIES
            or i.get("status") not in ("active", "graduated")
            or not _is_int(i.get("growth"))
            or not 0 <= i["growth"] <= 90
        ):
            raise invalid("宠物实例数据不合法。")
        if i["id"] in instance_ids:
            raise invalid("宠物实例编号重复。")
        instance_ids.add(i["id"])
    for e in payload["score_events"]:
        pid = e.get("pet_instance_id")
        if pid is not None and pid not in instance_ids:
            raise invalid("积分事件引用了不存在的宠物实例。")
    group_ids: set[int] = set()
    for g in payload.get("groups") or []:
        if (
            not isinstance(g, dict)
            or not _is_int(g.get("id"))
            or g.get("class_id") not in class_ids
            or not isinstance(g.get("name"), str)
            or not g["name"].strip()
        ):
            raise invalid("小组数据不合法。")
        if g["id"] in group_ids:
            raise invalid("小组编号重复。")
        group_ids.add(g["id"])
    seen_weeks: set[tuple[int, str]] = set()
    for w in payload.get("weekly_events") or []:
        if (
            not isinstance(w, dict)
            or w.get("class_id") not in class_ids
            or not isinstance(w.get("week_start"), str)
            or w.get("template_id") not in TEMPLATES_BY_ID
        ):
            raise invalid("周事件数据不合法。")
        key = (w["class_id"], w["week_start"])
        if key in seen_weeks:
            raise invalid("周事件数据重复。")
        seen_weeks.add(key)
    seen_elements: set[tuple[int, str]] = set()
    for g in payload.get("garden_elements") or []:
        if (
            not isinstance(g, dict)
            or g.get("class_id") not in class_ids
            or not isinstance(g.get("element_key"), str)
            or not _is_int(g.get("level"))
            or g["level"] < 1
        ):
            raise invalid("花园元素数据不合法。")
        key = (g["class_id"], g["element_key"])
        if key in seen_elements:
            raise invalid("花园元素数据重复。")
        seen_elements.add(key)
    for h in payload.get("honors") or []:
        if (
            not isinstance(h, dict)
            or h.get("class_id") not in class_ids
            or h.get("student_id") not in student_ids
        ):
            raise invalid("荣誉记录数据不合法。")
    return payload


def write_pre_import_backup(db: Session, backups_dir: Path) -> Path:
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = utcnow().replace(":", "").replace("-", "").replace("T", "-").rstrip("Z")
    path = backups_dir / f"pre-import-{stamp}.json"
    path.write_text(
        json.dumps(build_export(db), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path


def import_backup(db: Session, payload: dict) -> dict:
    """在单事务内替换全部数据；调用方负责提交/回滚。"""
    now = utcnow()
    db.execute(delete(Honor))
    db.execute(delete(GardenElement))
    db.execute(delete(WeeklyEvent))
    db.execute(delete(ScoreEvent))
    db.execute(delete(PetInstance))
    db.execute(delete(PetProgress))
    db.execute(delete(Student))
    db.execute(delete(Group))
    db.execute(delete(Class))
    db.flush()
    db.expunge_all()
    for c in payload["classes"]:
        db.add(
            Class(
                id=c["id"],
                name=c["name"],
                grade=c.get("grade"),
                color=c.get("color") or "moss",
                sort_order=c.get("sort_order") or 0,
                archived_at=c.get("archived_at"),
                created_at=c.get("created_at") or now,
                updated_at=c.get("updated_at") or now,
            )
        )
    db.flush()
    for g in payload.get("groups") or []:
        db.add(
            Group(
                id=g["id"],
                class_id=g["class_id"],
                name=str(g["name"])[:20],
                color=g.get("color") or "moss",
                sort_order=g.get("sort_order") or 0,
                created_at=g.get("created_at") or now,
                updated_at=g.get("updated_at") or now,
            )
        )
    db.flush()
    valid_group_ids = {g["id"] for g in payload.get("groups") or []}
    for s in payload["students"]:
        gid = s.get("group_id")
        safe_group_id = gid if _is_int(gid) and gid in valid_group_ids else None
        db.add(
            Student(
                id=s["id"],
                class_id=s["class_id"],
                name=s["name"],
                student_no=s.get("student_no"),
                seat_no=s.get("seat_no"),
                score=s["score"],
                species=s["species"],
                is_present=1 if s.get("is_present", 1) else 0,
                last_picked_at=s.get("last_picked_at"),
                group_id=safe_group_id,
                seat_row=s.get("seat_row"),
                seat_col=s.get("seat_col"),
                created_at=s.get("created_at") or now,
                updated_at=s.get("updated_at") or now,
            )
        )
    db.flush()
    for p in payload["pet_progress"]:
        db.add(
            PetProgress(
                student_id=p["student_id"],
                species=p["species"],
                best_level=p["best_level"],
                first_reached_at=p.get("first_reached_at") or now,
                last_reached_at=p.get("last_reached_at") or now,
            )
        )
    db.flush()
    instances = payload.get("pet_instances")
    instance_ids = {i["id"] for i in instances} if instances else set()
    if instances:
        for i in instances:
            db.add(
                PetInstance(
                    id=i["id"],
                    student_id=i["student_id"],
                    species=i["species"],
                    name=str(i.get("name") or "")[:20],
                    status=i["status"],
                    growth=i["growth"],
                    best_level=i.get("best_level") or 1,
                    created_at=i.get("created_at") or now,
                    graduated_at=i.get("graduated_at"),
                )
            )
    else:
        # v1 旧备份：按学生当前物种合成 active 实例，成长由旧分换算（保留旧等级边界）
        from petgarden.domain.dual_track import growth_from_legacy_score, level_from_growth

        for s in payload["students"]:
            growth = growth_from_legacy_score(s["score"])
            db.add(
                PetInstance(
                    student_id=s["id"],
                    species=s["species"],
                    name="",
                    status="active",
                    growth=growth,
                    best_level=level_from_growth(growth),
                    created_at=s.get("created_at") or now,
                )
            )
    db.flush()
    for e in payload["score_events"]:
        db.add(
            ScoreEvent(
                id=e["id"],
                class_id=e["class_id"],
                student_id=e["student_id"],
                delta=e["delta"],
                score_before=e["score_before"],
                score_after=e["score_after"],
                reason=e.get("reason"),
                created_at=e.get("created_at") or now,
                undone_at=e.get("undone_at"),
                growth_gain=e.get("growth_gain") or 0,
                pet_instance_id=(
                    e.get("pet_instance_id")
                    if instances and e.get("pet_instance_id") in instance_ids
                    else None
                ),
            )
        )
    for w in payload.get("weekly_events") or []:
        db.add(
            WeeklyEvent(
                id=w.get("id"),
                class_id=w["class_id"],
                week_start=w["week_start"],
                template_id=w["template_id"],
                swaps_used=w.get("swaps_used") or 0,
                disabled=w.get("disabled") or 0,
                completed_at=w.get("completed_at"),
                created_at=w.get("created_at") or now,
                updated_at=w.get("updated_at") or now,
            )
        )
    for g in payload.get("garden_elements") or []:
        db.add(
            GardenElement(
                id=g.get("id"),
                class_id=g["class_id"],
                element_key=g["element_key"],
                level=g["level"],
                updated_at=g.get("updated_at") or now,
            )
        )
    for h in payload.get("honors") or []:
        db.add(
            Honor(
                id=h.get("id"),
                class_id=h["class_id"],
                student_id=h["student_id"],
                week_start=h.get("week_start") or "",
                category=h.get("category") or "",
                title=h.get("title") or "",
                created_at=h.get("created_at") or now,
            )
        )
    db.flush()
    settings = payload.get("settings")
    if isinstance(settings, dict):
        for key in _SETTINGS_KEYS:
            value = settings.get(key)
            if isinstance(value, str) and value:
                set_setting(db, key, value)
    db.flush()
    return {
        "classes": len(payload["classes"]),
        "students": len(payload["students"]),
        "pet_progress": len(payload["pet_progress"]),
        "score_events": len(payload["score_events"]),
        "pet_instances": len(payload.get("pet_instances") or payload["students"]),
        "groups": len(payload.get("groups") or []),
        "weekly_events": len(payload.get("weekly_events") or []),
        "garden_elements": len(payload.get("garden_elements") or []),
        "honors": len(payload.get("honors") or []),
    }

def write_export_file(db: Session, exports_dir: Path) -> tuple[Path, dict]:
    """导出 JSON 到 data/exports/（不走浏览器下载目录，数据全在 U 盘）。"""
    exports_dir.mkdir(parents=True, exist_ok=True)
    payload = build_export(db)
    stamp = utcnow().replace(":", "").replace("-", "").replace("T", "-").rstrip("Z")
    path = exports_dir / f"petgarden-backup-{stamp}.json"
    counter = 1
    while path.exists():
        path = exports_dir / f"petgarden-backup-{stamp}-{counter}.json"
        counter += 1
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path, payload
