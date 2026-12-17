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
from petgarden.models import ScoreEvent, Student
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


def apply_score(db: Session, student: Student, delta: int, reason: str | None) -> dict:
    try:
        validate_delta(delta)
    except ValueError as exc:
        raise AppError(422, "VALIDATION_ERROR", str(exc)) from None

    pet = ensure_active_pet(db, student)
    weekly_before = weekly_score(db, student.id)
    gain = growth_gain(delta, _gained_today(db, student.id), pet.growth)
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

    return {
        "student": student_to_dict(db, student),
        "event": event_to_dict(event),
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
    latest = latest_event_for_student(db, student.id)
    if latest is None or latest.id != event.id:
        raise AppError(409, "EVENT_NOT_LATEST", "只能撤销该学生最新的一次记录。")
    pet = ensure_active_pet(db, student)
    if event.growth_gain and event.pet_instance_id == pet.id:
        pet.growth = max(0, pet.growth - event.growth_gain)
    event.undone_at = utcnow()
    student.updated_at = utcnow()
    db.flush()
    return {"student": student_to_dict(db, student), "event": event_to_dict(event)}
