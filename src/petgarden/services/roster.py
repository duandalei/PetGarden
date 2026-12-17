"""学生花名册服务：CRUD、批量导入、序列化（含派生字段）。"""

import random
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from petgarden.db import utcnow
from petgarden.domain.dual_track import (
    STATE_WORDS,
    day_bounds_utc,
    level_from_growth,
    pet_state,
    week_start_utc,
)
from petgarden.domain.personality import personality_tags
from petgarden.domain.pets import (
    NORMAL_SPECIES,
    SPECIES_NAMES,
    divine_unlocked,
    stage_from_level,
)
from petgarden.errors import AppError
from petgarden.models import Class, PetInstance, PetProgress, ScoreEvent, Student

_rng = random.SystemRandom()


def progress_map(db: Session, student_id: int) -> dict[str, int]:
    rows = db.scalars(
        select(PetProgress).where(PetProgress.student_id == student_id)
    ).all()
    return {row.species: row.best_level for row in rows}


def ensure_progress(db: Session, student_id: int, species: str) -> PetProgress:
    row = db.get(PetProgress, (student_id, species))
    if row is None:
        now = utcnow()
        row = PetProgress(
            student_id=student_id,
            species=species,
            best_level=1,
            first_reached_at=now,
            last_reached_at=now,
        )
        db.add(row)
    return row


def active_pet(db: Session, student_id: int) -> PetInstance | None:
    return db.scalar(
        select(PetInstance)
        .where(PetInstance.student_id == student_id, PetInstance.status == "active")
        .order_by(PetInstance.id.desc())
        .limit(1)
    )


def ensure_active_pet(db: Session, student: Student, name: str = "") -> PetInstance:
    pet = active_pet(db, student.id)
    if pet is None:
        pet = PetInstance(
            student_id=student.id,
            species=student.species,
            name=name,
            status="active",
            growth=0,
            best_level=1,
            created_at=utcnow(),
        )
        db.add(pet)
        db.flush()
    return pet


def weekly_score(db: Session, student_id: int) -> int:
    """本周表现：周一以来未撤销事件 delta 之和（教师视图数值）。"""
    total = db.scalar(
        select(func.coalesce(func.sum(ScoreEvent.delta), 0)).where(
            ScoreEvent.student_id == student_id,
            ScoreEvent.undone_at.is_(None),
            ScoreEvent.created_at >= week_start_utc(),
        )
    )
    return int(total or 0)


def _today_positive(db: Session, student_id: int) -> bool:
    start, end = day_bounds_utc()
    found = db.scalar(
        select(ScoreEvent.id)
        .where(
            ScoreEvent.student_id == student_id,
            ScoreEvent.delta > 0,
            ScoreEvent.undone_at.is_(None),
            ScoreEvent.created_at >= start,
            ScoreEvent.created_at < end,
        )
        .limit(1)
    )
    return found is not None


def _personality(db: Session, student_id: int) -> list[dict]:
    reasons = db.scalars(
        select(ScoreEvent.reason).where(
            ScoreEvent.student_id == student_id,
            ScoreEvent.delta > 0,
            ScoreEvent.undone_at.is_(None),
        )
    ).all()
    return personality_tags(list(reasons))


def student_to_dict(db: Session, student: Student) -> dict:
    levels = progress_map(db, student.id)
    unlocked = divine_unlocked(levels)
    pet = ensure_active_pet(db, student)
    growth = pet.growth
    level = level_from_growth(growth)
    weekly = weekly_score(db, student.id)
    today_pos = _today_positive(db, student.id)
    # 新伙伴：成长为 0 且从未被表扬过 -> 好奇
    is_new = growth == 0 and not today_pos and weekly <= 0
    state = pet_state(
        is_present=bool(student.is_present), today_positive=today_pos, is_new=is_new
    )
    return {
        "id": student.id,
        "class_id": student.class_id,
        "name": student.name,
        "student_no": student.student_no,
        "seat_no": student.seat_no,
        # 双轨：growth 只涨；weekly_score 本周表现（教师视图）；
        # score 保留为 weekly_score 别名兼容旧前端，level/stage 由成长定。
        "growth": growth,
        "weekly_score": weekly,
        "score": weekly,
        "level": level,
        "stage": stage_from_level(level),
        "pet_state": state,
        "state_word": STATE_WORDS[state],
        "mood": "happy" if state == "happy" else "neutral",
        "score_percent": round(growth / 90 * 100),
        "species": pet.species,
        "species_name": SPECIES_NAMES.get(pet.species, pet.species),
        "pet_id": pet.id,
        "pet_name": pet.name,
        "personality_tags": _personality(db, student.id),
        "best_level": max(levels.get(pet.species, 1), pet.best_level),
        "can_switch_pet": growth >= 90,
        "divine_unlocked": unlocked,
        "is_present": bool(student.is_present),
        "group_id": student.group_id,
        "seat_row": student.seat_row,
        "seat_col": student.seat_col,
        "last_picked_at": student.last_picked_at,
        "updated_at": student.updated_at,
    }


def event_to_dict(event: ScoreEvent) -> dict:
    return {
        "id": event.id,
        "class_id": event.class_id,
        "student_id": event.student_id,
        "delta": event.delta,
        "score_before": event.score_before,
        "score_after": event.score_after,
        "reason": event.reason,
        "created_at": event.created_at,
        "undone_at": event.undone_at,
        "growth_gain": event.growth_gain,
        "pet_instance_id": event.pet_instance_id,
    }


def get_class_or_404(db: Session, class_id: int) -> Class:
    cls = db.get(Class, class_id)
    if cls is None:
        raise AppError(404, "CLASS_NOT_FOUND", "班级不存在。")
    return cls


def get_student_or_404(db: Session, student_id: int) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "学生不存在。")
    return student


def class_to_summary(db: Session, cls: Class) -> dict:
    students = db.scalars(
        select(Student).where(Student.class_id == cls.id)
    ).all()
    count = len(students)
    avg = 0.0  # P1 大屏/列表不展示数值均分，保留字段兼容
    ordered = sorted(
        students, key=lambda s: (s.seat_no is None, s.seat_no or 0, s.id)
    )
    preview = list(dict.fromkeys(s.species for s in ordered))[:3]
    # 本周覆盖率（选班首页卡片用）：本周被表扬过的学生占比
    from petgarden.domain.dual_track import week_start_utc as _week_start

    praised = {
        sid
        for sid in db.scalars(
            select(ScoreEvent.student_id).where(
                ScoreEvent.class_id == cls.id,
                ScoreEvent.delta > 0,
                ScoreEvent.undone_at.is_(None),
                ScoreEvent.created_at >= _week_start(),
            )
        ).all()
    }
    return {
        "id": cls.id,
        "name": cls.name,
        "grade": cls.grade,
        "color": cls.color,
        "sort_order": cls.sort_order,
        "student_count": count,
        "average_score": avg,
        "preview_species": preview,
        "archived": cls.archived_at is not None,
        "archived_at": cls.archived_at,
        "weekly_coverage": round(len(praised) / count, 3) if count else 0,
        "created_at": cls.created_at,
        "updated_at": cls.updated_at,
    }


def check_duplicate_no(
    db: Session, class_id: int, student_no: str | None, exclude_id: int | None = None
) -> None:
    if not student_no:
        return
    stmt = select(Student).where(
        Student.class_id == class_id, Student.student_no == student_no
    )
    if exclude_id is not None:
        stmt = stmt.where(Student.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise AppError(409, "DUPLICATE_STUDENT_NO", f"学号 {student_no} 在该班已存在。")


def create_student(
    db: Session,
    class_id: int,
    name: str,
    student_no: str | None,
    seat_no: int | None,
    species: str | None,
    pet_name: str = "",
) -> Student:
    get_class_or_404(db, class_id)
    check_duplicate_no(db, class_id, student_no)
    chosen = species or _rng.choice(NORMAL_SPECIES)
    if chosen not in NORMAL_SPECIES:
        raise AppError(422, "INVALID_SPECIES", "新建学生只能选择普通物种。")
    now = utcnow()
    student = Student(
        class_id=class_id,
        name=name,
        student_no=student_no or None,
        seat_no=seat_no,
        score=0,
        species=chosen,
        is_present=1,
        created_at=now,
        updated_at=now,
    )
    db.add(student)
    db.flush()
    ensure_progress(db, student.id, chosen)
    db.add(
        PetInstance(
            student_id=student.id,
            species=chosen,
            name=(pet_name or "").strip()[:20],
            status="active",
            growth=0,
            best_level=1,
            created_at=now,
        )
    )
    db.flush()
    return student


def sort_students(students: list[Student], sort: str) -> list[Student]:
    if sort == "name":
        return sorted(students, key=lambda s: (s.name, s.id))
    # P1 删除按分排序：score 入参按座位序处理，不产生排名
    return sorted(students, key=lambda s: (s.seat_no is None, s.seat_no or 0, s.id))


_SPLIT_RE = re.compile(r"[,，\t]")
MAX_BULK_LINES = 200


def parse_bulk_text(text: str, existing_nos: set[str]) -> dict:
    lines = text.splitlines()
    if len(lines) > MAX_BULK_LINES:
        raise AppError(422, "VALIDATION_ERROR", f"一次最多导入 {MAX_BULK_LINES} 行。")
    created: list[dict] = []
    skipped: list[dict] = []
    errors: list[dict] = []
    seen_nos: set[str] = set(existing_nos)
    for idx, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            skipped.append({"line": idx, "reason": "EMPTY_LINE", "text": raw})
            continue
        parts = [p.strip() for p in _SPLIT_RE.split(line)]
        name = parts[0] if parts else ""
        if not name:
            errors.append({"line": idx, "reason": "EMPTY_NAME", "text": raw})
            continue
        if len(name) > 20:
            errors.append({"line": idx, "reason": "NAME_TOO_LONG", "text": raw})
            continue
        student_no = parts[1] if len(parts) > 1 and parts[1] else None
        seat_no: int | None = None
        if len(parts) > 2 and parts[2]:
            try:
                seat_no = int(parts[2])
                if not 1 <= seat_no <= 99:
                    raise ValueError
            except ValueError:
                errors.append({"line": idx, "reason": "INVALID_SEAT", "text": raw})
                continue
        if student_no and len(student_no) > 20:
            errors.append({"line": idx, "reason": "INVALID_STUDENT_NO", "text": raw})
            continue
        if student_no and student_no in seen_nos:
            skipped.append({"line": idx, "reason": "DUPLICATE_STUDENT_NO", "text": raw})
            continue
        if student_no:
            seen_nos.add(student_no)
        created.append(
            {"line": idx, "name": name, "student_no": student_no, "seat_no": seat_no}
        )
    return {"created": created, "skipped": skipped, "errors": errors}


def bulk_create_students(db: Session, class_id: int, text: str) -> dict:
    get_class_or_404(db, class_id)
    existing = db.scalars(
        select(Student.student_no).where(
            Student.class_id == class_id,
            Student.student_no.is_not(None),
            Student.student_no != "",
        )
    ).all()
    parsed = parse_bulk_text(text, set(existing))
    created_students = [
        create_student(db, class_id, item["name"], item["student_no"], item["seat_no"], None)
        for item in parsed["created"]
    ]
    db.flush()
    return {
        "created": [student_to_dict(db, s) for s in created_students],
        "skipped": parsed["skipped"],
        "errors": parsed["errors"],
    }


def latest_event_for_student(db: Session, student_id: int) -> ScoreEvent | None:
    return db.scalar(
        select(ScoreEvent)
        .where(ScoreEvent.student_id == student_id, ScoreEvent.undone_at.is_(None))
        .order_by(ScoreEvent.id.desc())
        .limit(1)
    )


def recent_events(db: Session, student_id: int, limit: int = 5) -> list[ScoreEvent]:
    return list(
        db.scalars(
            select(ScoreEvent)
            .where(ScoreEvent.student_id == student_id)
            .order_by(ScoreEvent.id.desc())
            .limit(limit)
        ).all()
    )


def class_average(db: Session, class_id: int) -> float:
    value = db.scalar(
        select(func.coalesce(func.avg(Student.score), 0.0)).where(
            Student.class_id == class_id
        )
    )
    return round(float(value or 0.0), 1)