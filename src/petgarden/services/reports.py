"""数据复利与归档（P3）：周报、家长会一页纸、CSV 导出、学期归档。

家长材料硬规则：无排名、无减分，只呈现成长与行为亮点。
"""

from __future__ import annotations

import csv
import io
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from petgarden.db import utcnow
from petgarden.domain.dual_track import local_date_of, week_bounds_utc, week_monday
from petgarden.domain.ecology import CATEGORY_NAMES, reason_category
from petgarden.errors import AppError
from petgarden.models import Class, Group, Honor, PetInstance, ScoreEvent
from petgarden.services.ecology import (
    class_students,
    garden_elements,
    groups_payload,
    week_events,
    weekly_event_progress,
)
from petgarden.services.roster import (
    class_to_summary,
    create_student,
    get_class_or_404,
    get_student_or_404,
    student_to_dict,
)


def _normalize_ts(value: str) -> str:
    """把历史时间戳统一成 UTC ISO Z 串，供字符串区间比较。"""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
            try:
                dt = datetime.strptime(value.strip(), fmt)
                break
            except ValueError:
                continue
        else:
            return value
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _local_date_str(value: str) -> str:
    return local_date_of(value).isoformat()


def weekly_report(db: Session, class_id: int) -> dict:
    """教师周报：覆盖率、类别分布、集中度、花园事件与小组阶段。"""
    cls = get_class_or_404(db, class_id)
    monday = week_monday()
    students = class_students(db, class_id)
    events = week_events(db, class_id, monday)
    positive = [e for e in events if e.delta > 0]
    praised_ids = {e.student_id for e in positive}
    categories = Counter(reason_category(e.reason) for e in positive)
    reasons = Counter(e.reason for e in positive if e.reason)
    per_student = Counter(e.student_id for e in positive)
    total_positive = len(positive)
    top_count = max(1, round(len(students) * 0.2)) if students else 1
    top_share = (
        sum(c for _, c in per_student.most_common(top_count)) / total_positive
        if total_positive
        else 0.0
    )
    unseen = [
        {"id": s.id, "name": s.name}
        for s in students
        if s.is_present and s.id not in praised_ids
    ]
    concentration_note = (
        "表扬比较集中，可以多留意安静的孩子。" if top_share > 0.6 and total_positive >= 10 else ""
    )
    return {
        "class": class_to_summary(db, cls),
        "week_start": monday.isoformat(),
        "student_count": len(students),
        "positive_events": total_positive,
        "praised_count": len(praised_ids),
        "coverage_ratio": round(len(praised_ids) / len(students), 3) if students else 0,
        "categories": [
            {"key": k, "name": CATEGORY_NAMES.get(k, k), "count": v}
            for k, v in categories.most_common()
        ],
        "top_reasons": [
            {"reason": r, "count": c} for r, c in reasons.most_common(5)
        ],
        "concentration": {"top_share": round(top_share, 3), "note": concentration_note or None},
        "concentration_top20_share": round(top_share, 3),
        "concentration_note": concentration_note,
        "unseen": unseen,
        "unseen_students": unseen,
        "weekly_event": weekly_event_progress(db, class_id, monday),
        "groups": groups_payload(db, class_id, monday, teacher=True),
        "garden_elements": garden_elements(db, class_id),
    }


def parent_sheet(db: Session, student_id: int) -> dict:
    """家长会一页纸：成长曲线 + 行为亮点 + 伙伴相册摘要。无排名无减分。"""
    student = get_student_or_404(db, student_id)
    cls = get_class_or_404(db, student.class_id)
    info = student_to_dict(db, student)
    events = [
        e
        for e in db.scalars(
            select(ScoreEvent)
            .where(
                ScoreEvent.student_id == student_id,
                ScoreEvent.delta > 0,
                ScoreEvent.undone_at.is_(None),
            )
            .order_by(ScoreEvent.id.desc())
        ).all()
    ]
    reasons = Counter(e.reason for e in events if e.reason)
    categories = Counter(reason_category(e.reason) for e in events)
    monday = week_monday()
    curve = []
    for offset in range(7, -1, -1):
        week = monday - timedelta(days=7 * offset)
        start, end = week_bounds_utc(week)
        count = sum(
            1 for e in events if start <= _normalize_ts(e.created_at) < end
        )
        curve.append({"week_start": week.isoformat(), "count": count, "positive_count": count})
    pets = db.scalars(
        select(PetInstance)
        .where(PetInstance.student_id == student_id)
        .order_by(PetInstance.id)
    ).all()
    honors = db.scalars(
        select(Honor)
        .where(Honor.student_id == student_id)
        .order_by(Honor.week_start.desc())
    ).all()
    from petgarden.domain.dual_track import level_from_growth
    from petgarden.domain.pets import SPECIES_NAMES

    companions = [
        {
            "id": p.id,
            "species": p.species,
            "species_name": SPECIES_NAMES.get(p.species, p.species),
            "name": p.name,
            "status": p.status,
            "growth": p.growth,
            "level": level_from_growth(p.growth),
            "best_level": p.best_level,
            "created_at": p.created_at,
            "graduated_at": p.graduated_at,
        }
        for p in pets
        if p.status == "graduated"
    ]
    highlights = [
        {
            "reason": e.reason or "被表扬",
            "created_at": e.created_at,
            "date": _local_date_str(e.created_at),
        }
        for e in events[:5]
    ]
    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "class_name": cls.name,
            "grade": cls.grade,
        },
        "class_name": cls.name,
        "pet": {
            "species": info["species"],
            "name": info["pet_name"],
            "species_name": info["species_name"],
            "level": info["level"],
            "stage": info["stage"],
            "growth": info["growth"],
        },
        "personality_tags": info["personality_tags"],
        "total_praise": len(events),
        "top_reasons": [
            {"reason": r, "count": c} for r, c in reasons.most_common(3)
        ],
        "categories": [
            {"key": k, "name": CATEGORY_NAMES.get(k, k), "count": v}
            for k, v in categories.most_common()
        ],
        "weekly_curve": curve,
        "highlights": highlights,
        "recent_highlights": highlights,
        "companions": companions,
        "honors": [
            {"title": h.title, "week_start": h.week_start} for h in honors
        ],
    }


def _stamp() -> str:
    return utcnow().replace(":", "").replace("-", "").replace("T", "-").rstrip("Z")


def export_class_csv(db: Session, class_id: int, exports_dir: Path) -> dict:
    """导出学生汇总与事件流水两份 CSV 到 data/exports/（UTF-8 BOM 兼容 Excel）。"""
    cls = get_class_or_404(db, class_id)
    exports_dir.mkdir(parents=True, exist_ok=True)
    students = class_students(db, class_id)
    groups = {g.id: g.name for g in db.scalars(select(Group).where(Group.class_id == class_id)).all()}
    stamp = _stamp()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["姓名", "学号", "座位号", "小组", "宠物", "宠物名字", "等级", "成长值", "本周表现"])
    for s in students:
        info = student_to_dict(db, s)
        writer.writerow(
            [
                s.name,
                s.student_no or "",
                s.seat_no or "",
                groups.get(s.group_id or 0, ""),
                info["species_name"],
                info["pet_name"],
                info["level"],
                info["growth"],
                info["weekly_score"],
            ]
        )
    students_file = exports_dir / f"petgarden-class{class_id}-students-{stamp}.csv"
    students_file.write_text("﻿" + buf.getvalue(), encoding="utf-8")

    names = {s.id: s.name for s in students}
    events = db.scalars(
        select(ScoreEvent)
        .where(ScoreEvent.class_id == class_id)
        .order_by(ScoreEvent.id)
    ).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["时间(本地)", "学生", "分值", "原因", "类别", "已撤销"])
    for e in events:
        writer.writerow(
            [
                local_date_of(e.created_at).isoformat(),
                names.get(e.student_id, ""),
                e.delta,
                e.reason or "",
                CATEGORY_NAMES.get(reason_category(e.reason), "") if e.delta > 0 else "提醒",
                "是" if e.undone_at else "",
            ]
        )
    events_file = exports_dir / f"petgarden-class{class_id}-events-{stamp}.csv"
    events_file.write_text("﻿" + buf.getvalue(), encoding="utf-8")
    return {
        "ok": True,
        "class_name": cls.name,
        "files": [students_file.name, events_file.name],
        "location": "已保存到 U 盘 data 文件夹的 exports 里。文件包含学生姓名，请妥善保管。",
    }


def archive_class(db: Session, class_id: int) -> dict:
    cls = get_class_or_404(db, class_id)
    if cls.archived_at:
        raise AppError(409, "ALREADY_ARCHIVED", "这个班级已经归档了。")
    cls.archived_at = utcnow()
    cls.updated_at = cls.archived_at
    db.flush()
    return {"class": class_to_summary(db, cls)}


def unarchive_class(db: Session, class_id: int) -> dict:
    cls = get_class_or_404(db, class_id)
    cls.archived_at = None
    cls.updated_at = utcnow()
    db.flush()
    return {"class": class_to_summary(db, cls)}


def new_term(
    db: Session,
    class_id: int,
    *,
    name: str | None,
    grade: str | None,
    carry_students: bool,
    archive_old: bool,
) -> dict:
    """新学期开张：建新班，可沿用名单（座位/学号/分组名），宠物全新成长。"""
    old = get_class_or_404(db, class_id)
    now = utcnow()
    new_cls = Class(
        name=(name or old.name).strip()[:30],
        grade=grade if grade is not None else old.grade,
        color=old.color,
        sort_order=old.sort_order,
        created_at=now,
        updated_at=now,
    )
    db.add(new_cls)
    db.flush()
    copied = 0
    if carry_students:
        old_groups = {
            g.id: g
            for g in db.scalars(select(Group).where(Group.class_id == class_id)).all()
        }
        new_groups: dict[int, Group] = {}
        for g in old_groups.values():
            ng = Group(
                class_id=new_cls.id,
                name=g.name,
                color=g.color,
                sort_order=g.sort_order,
                created_at=now,
                updated_at=now,
            )
            db.add(ng)
            db.flush()
            new_groups[g.id] = ng
        for s in class_students(db, class_id):
            created = create_student(
                db, new_cls.id, s.name, s.student_no, s.seat_no, None
            )
            created.seat_row = s.seat_row
            created.seat_col = s.seat_col
            if s.group_id and s.group_id in new_groups:
                created.group_id = new_groups[s.group_id].id
            copied += 1
        db.flush()
    if archive_old and not old.archived_at:
        old.archived_at = now
        old.updated_at = now
        db.flush()
    return {"class": class_to_summary(db, new_cls), "copied_students": copied}
