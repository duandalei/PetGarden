"""双轨积分与撤销服务（P1）。

- 正向表扬：本周表现 +delta，成长值按每日上限累积（只涨）。
- 减分：只记本周表现与教师历史，成长不扣、大屏无可见变化。
- 撤销：回滚本周表现与本次成长增量（撤销表扬才扣回成长，
  因为那次表扬被认定为误触；减分撤销不影响成长）。
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from petgarden.db import utcnow
from petgarden.domain.dual_track import day_bounds_utc, growth_gain, level_from_growth
from petgarden.domain.scoring import validate_delta
from petgarden.errors import AppError
from petgarden.models import Class, Group, ScoreEvent, Student
from petgarden.services.pet_progress import sync_progress
from petgarden.services.roster import (
    ensure_active_pet,
    event_to_dict,
    latest_event_for_student,
    student_to_dict,
    weekly_score,
)


def _gained_today(db: Session, student_id: int) -> int:
    start, end = day_bounds_utc()
    total = db.scalar(
        select(func.coalesce(func.sum(ScoreEvent.growth_gain), 0)).where(
            ScoreEvent.student_id == student_id,
            ScoreEvent.undone_at.is_(None),
            ScoreEvent.created_at >= start,
            ScoreEvent.created_at < end,
        )
    )
    return int(total or 0)


def apply_score(
    db: Session,
    student: Student,
    delta: int,
    reason: str | None,
    *,
    growth_cap_override: int | None = None,
) -> dict:
    try:
        validate_delta(delta)
    except ValueError as exc:
        raise AppError(422, "VALIDATION_ERROR", str(exc)) from None
    cls = db.get(Class, student.class_id)
    if cls is not None and cls.archived_at:
        raise AppError(409, "CLASS_ARCHIVED", "这个班级已学期归档，只读可查，不能再加减分。")

    pet = ensure_active_pet(db, student)
    weekly_before = weekly_score(db, student.id)
    gain = growth_gain(delta, _gained_today(db, student.id), pet.growth)
    if growth_cap_override is not None:
        gain = min(gain, growth_cap_override)
    level_before = level_from_growth(pet.growth)
    pet.growth += gain
    level_after = level_from_growth(pet.growth)
    if level_after > pet.best_level:
        pet.best_level = level_after

    event = ScoreEvent(
        class_id=student.class_id,
        student_id=student.id,
        delta=delta,
        score_before=weekly_before,
        score_after=weekly_before + delta,
        reason=reason or None,
        created_at=utcnow(),
        undone_at=None,
        growth_gain=gain,
        pet_instance_id=pet.id,
    )
    db.add(event)
    student.species = pet.species
    student.score = max(0, min(100, weekly_before + delta))
    student.updated_at = utcnow()
    db.flush()
    sync_progress(db, student)
    db.flush()
    db.refresh(event)

    # 周事件达成瞬间判定（触发全班庆祝）；减分不影响事件进度
    event_just_completed = False
    weekly_event = None
    if delta > 0:
        from petgarden.services.ecology import (
            check_weekly_completion,
            weekly_event_progress,
        )

        event_just_completed = check_weekly_completion(db, student.class_id)
        weekly_event = weekly_event_progress(db, student.class_id)
    return {
        "student": student_to_dict(db, student),
        "event": event_to_dict(event),
        "weekly_event": weekly_event,
        "event_just_completed": event_just_completed,
        "growth_gain": gain,
        "daily_cap_reached": delta > 0 and gain < delta,
        "level_up": level_after > level_before,
        "stage_changed": level_after != level_before,
        "can_undo": True,
    }


def undo_event(db: Session, event_id: int) -> dict:
    event = db.get(ScoreEvent, event_id)
    if event is None:
        raise AppError(404, "EVENT_NOT_FOUND", "积分事件不存在。")
    if event.undone_at is not None:
        raise AppError(409, "EVENT_ALREADY_UNDONE", "这条记录已经撤销过了。")
    student = db.get(Student, event.student_id)
    if student is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "学生不存在。")
    cls = db.get(Class, student.class_id)
    if cls is not None and cls.archived_at:
        raise AppError(409, "CLASS_ARCHIVED", "这个班级已学期归档，只读可查，不能再撤销记录。")
    latest = latest_event_for_student(db, student.id)
    if latest is None or latest.id != event.id:
        raise AppError(409, "EVENT_NOT_LATEST", "只能撤销该学生最新的一次记录。")
    pet = ensure_active_pet(db, student)
    if event.growth_gain and event.pet_instance_id == pet.id:
        pet.growth = max(0, pet.growth - event.growth_gain)
    event.undone_at = utcnow()
    student.updated_at = utcnow()
    db.flush()
    if event.delta > 0:
        from petgarden.services.ecology import reconcile_weekly_completion

        reconcile_weekly_completion(db, student.class_id)
    return {"student": student_to_dict(db, student), "event": event_to_dict(event)}


def apply_batch_score(
    db: Session,
    class_id: int,
    *,
    scope: str,
    group_id: int | None,
    delta: int,
    reason: str | None,
) -> dict:
    """小组/全班表扬：每位在场学生一条事件，成长固定至多 +1，可整批撤销。"""
    cls = db.get(Class, class_id)
    if cls is None:
        raise AppError(404, "CLASS_NOT_FOUND", "班级不存在。")
    if cls.archived_at:
        raise AppError(409, "CLASS_ARCHIVED", "这个班级已学期归档，只读可查。")
    stmt = select(Student).where(Student.class_id == class_id, Student.is_present == 1)
    if scope == "group":
        group = db.get(Group, group_id) if group_id else None
        if group is None or group.class_id != class_id:
            raise AppError(404, "GROUP_NOT_FOUND", "小组不存在。")
        stmt = stmt.where(Student.group_id == group_id)
    students = list(db.scalars(stmt.order_by(Student.seat_no.is_(None), Student.seat_no, Student.id)).all())
    if not students:
        raise AppError(409, "NO_STUDENTS", "没有在场的学生可以表扬。")
    results = [
        apply_score(db, s, delta, reason, growth_cap_override=1) for s in students
    ]
    return {
        "count": len(results),
        "event_ids": [r["event"]["id"] for r in results],
        "students": [r["student"] for r in results],
        "weekly_event": results[-1]["weekly_event"],
        "event_just_completed": any(r["event_just_completed"] for r in results),
    }


def undo_batch(db: Session, event_ids: list[int]) -> dict:
    """整批撤销：逐条回滚成长与本周表现（不要求是每生最新一条）。"""
    targets: list[tuple[ScoreEvent, Student]] = []
    affected_classes: set[int] = set()
    for event_id in event_ids:
        event = db.get(ScoreEvent, event_id)
        if event is None or event.undone_at is not None:
            continue
        student = db.get(Student, event.student_id)
        if student is None:
            continue
        cls = db.get(Class, student.class_id)
        if cls is not None and cls.archived_at:
            raise AppError(409, "CLASS_ARCHIVED", "这个班级已学期归档，只读可查，不能再撤销记录。")
        targets.append((event, student))
        affected_classes.add(student.class_id)
    undone = 0
    students: dict[int, dict] = {}
    touched_positive = False
    for event, student in targets:
        pet = ensure_active_pet(db, student)
        if event.growth_gain and event.pet_instance_id == pet.id:
            pet.growth = max(0, pet.growth - event.growth_gain)
        event.undone_at = utcnow()
        student.updated_at = utcnow()
        undone += 1
        touched_positive = touched_positive or event.delta > 0
        students[student.id] = student
    db.flush()
    if touched_positive:
        from petgarden.services.ecology import reconcile_weekly_completion

        for class_id in affected_classes:
            reconcile_weekly_completion(db, class_id)
    return {
        "undone": undone,
        "students": [student_to_dict(db, s) for s in students.values()],
    }
