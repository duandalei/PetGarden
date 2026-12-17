"""班级生态与数据复利路由（P2/P3）：小组、周事件、仪式、公平提醒、
周报、家长一页纸、CSV、学期归档。减分/排名永不上大屏与家长材料。"""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from petgarden.db import utcnow
from petgarden.deps import get_db
from petgarden.errors import AppError
from petgarden.models import Group, Student
from petgarden.schemas import (
    AssignGroupIn,
    AutoGroupIn,
    BatchScoreIn,
    BatchUndoIn,
    FairnessDismissIn,
    GroupIn,
    GroupPatch,
    NewTermIn,
)
from petgarden.services import ecology, reports
from petgarden.services.roster import get_class_or_404, get_student_or_404, student_to_dict
from petgarden.services.scoring import apply_batch_score, undo_batch

router = APIRouter(tags=["ecology"])


@router.get("/api/classes/{class_id}/ecology")
def get_ecology(class_id: int, db: Session = Depends(get_db)) -> dict:
    return ecology.ecology_payload(db, class_id, teacher=True)


@router.post("/api/classes/{class_id}/groups", status_code=201)
def create_group(class_id: int, body: GroupIn, db: Session = Depends(get_db)) -> dict:
    group = ecology.create_group(db, class_id, body.name, body.color)
    return {"group": {"id": group.id, "name": group.name, "color": group.color}}


@router.patch("/api/groups/{group_id}")
def patch_group(group_id: int, body: GroupPatch, db: Session = Depends(get_db)) -> dict:
    group = db.get(Group, group_id)
    if group is None:
        raise AppError(404, "GROUP_NOT_FOUND", "小组不存在。")
    ecology.ensure_class_writable(get_class_or_404(db, group.class_id))
    if body.name is not None:
        group.name = body.name.strip()
    if body.color is not None:
        group.color = body.color
    if body.sort_order is not None:
        group.sort_order = body.sort_order
    group.updated_at = utcnow()
    db.flush()
    return {"ok": True}


@router.delete("/api/groups/{group_id}", status_code=204)
def delete_group(group_id: int, db: Session = Depends(get_db)) -> Response:
    group = db.get(Group, group_id)
    if group is None:
        raise AppError(404, "GROUP_NOT_FOUND", "小组不存在。")
    ecology.ensure_class_writable(get_class_or_404(db, group.class_id))
    for student in db.scalars(select(Student).where(Student.group_id == group_id)).all():
        student.group_id = None
    db.delete(group)
    db.flush()
    return Response(status_code=204)


@router.post("/api/classes/{class_id}/groups/auto")
def auto_group(class_id: int, body: AutoGroupIn, db: Session = Depends(get_db)) -> dict:
    return {"groups": ecology.auto_group(db, class_id, body.group_count)}


@router.post("/api/classes/{class_id}/groups/assign")
def assign_group(class_id: int, body: AssignGroupIn, db: Session = Depends(get_db)) -> dict:
    ecology.ensure_class_writable(get_class_or_404(db, class_id))
    student = get_student_or_404(db, body.student_id)
    if student.class_id != class_id:
        raise AppError(422, "VALIDATION_ERROR", "学生不在这个班级。")
    if body.group_id is not None:
        group = db.get(Group, body.group_id)
        if group is None or group.class_id != class_id:
            raise AppError(404, "GROUP_NOT_FOUND", "小组不存在。")
    student.group_id = body.group_id
    student.updated_at = utcnow()
    db.flush()
    return {"student": student_to_dict(db, student)}


@router.post("/api/classes/{class_id}/weekly-event/swap")
def swap_event(class_id: int, db: Session = Depends(get_db)) -> dict:
    return {"weekly_event": ecology.swap_weekly_event(db, class_id)}


@router.post("/api/classes/{class_id}/weekly-event/disable")
def disable_event(class_id: int, db: Session = Depends(get_db)) -> dict:
    return {"weekly_event": ecology.set_weekly_event_disabled(db, class_id, True)}


@router.post("/api/classes/{class_id}/weekly-event/enable")
def enable_event(class_id: int, db: Session = Depends(get_db)) -> dict:
    return {"weekly_event": ecology.set_weekly_event_disabled(db, class_id, False)}


@router.get("/api/classes/{class_id}/fairness")
def fairness(class_id: int, db: Session = Depends(get_db)) -> dict:
    return ecology.fairness_reminders(db, class_id)


@router.post("/api/classes/{class_id}/fairness/dismiss")
def fairness_dismiss(
    class_id: int, body: FairnessDismissIn, db: Session = Depends(get_db)
) -> dict:
    return ecology.dismiss_fairness(db, class_id, body.key)


@router.get("/api/classes/{class_id}/ritual")
def ritual(class_id: int, db: Session = Depends(get_db)) -> dict:
    return ecology.ritual_payload(db, class_id)


@router.post("/api/classes/{class_id}/ritual/complete")
def ritual_complete(class_id: int, db: Session = Depends(get_db)) -> dict:
    return ecology.complete_ritual(db, class_id)


@router.post("/api/classes/{class_id}/score-batch")
def score_batch(class_id: int, body: BatchScoreIn, db: Session = Depends(get_db)) -> dict:
    return apply_batch_score(
        db,
        class_id,
        scope=body.scope,
        group_id=body.group_id,
        delta=body.delta,
        reason=body.reason,
    )


@router.post("/api/score-events/batch-undo")
def batch_undo(body: BatchUndoIn, db: Session = Depends(get_db)) -> dict:
    return undo_batch(db, body.event_ids)


@router.get("/api/classes/{class_id}/weekly-report")
def weekly_report(class_id: int, db: Session = Depends(get_db)) -> dict:
    return reports.weekly_report(db, class_id)


@router.get("/api/students/{student_id}/parent-sheet")
def parent_sheet(student_id: int, db: Session = Depends(get_db)) -> dict:
    return reports.parent_sheet(db, student_id)


@router.post("/api/classes/{class_id}/export-csv")
def export_csv(class_id: int, request: Request, db: Session = Depends(get_db)) -> dict:
    return reports.export_class_csv(db, class_id, request.app.state.settings.exports_dir)


@router.post("/api/classes/{class_id}/archive")
def archive(class_id: int, db: Session = Depends(get_db)) -> dict:
    return reports.archive_class(db, class_id)


@router.post("/api/classes/{class_id}/unarchive")
def unarchive(class_id: int, db: Session = Depends(get_db)) -> dict:
    return reports.unarchive_class(db, class_id)


@router.post("/api/classes/{class_id}/new-term", status_code=201)
def new_term(class_id: int, body: NewTermIn, db: Session = Depends(get_db)) -> dict:
    return reports.new_term(
        db,
        class_id,
        name=body.name,
        grade=body.grade,
        carry_students=body.carry_students,
        archive_old=body.archive_old,
    )
