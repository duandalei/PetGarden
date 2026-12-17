"""宠物进度同步、毕业换宠与伙伴相册（P1）。"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from petgarden.db import utcnow
from petgarden.domain.dual_track import level_from_growth
from petgarden.domain.pets import (
    DIVINE_SPECIES,
    SPECIES_CATALOG,
    SPECIES_NAMES,
    divine_unlocked,
)
from petgarden.domain.personality import personality_tags
from petgarden.errors import AppError
from petgarden.models import PetInstance, ScoreEvent, Student
from petgarden.services.roster import (
    ensure_active_pet,
    ensure_progress,
    progress_map,
    student_to_dict,
)


def sync_progress(db: Session, student: Student) -> None:
    """把当前宠物等级同步到 pet_progress 历史最高（只升不降，图鉴口径）。"""
    pet = ensure_active_pet(db, student)
    progress = ensure_progress(db, student.id, pet.species)
    level = level_from_growth(pet.growth)
    if level > progress.best_level:
        progress.best_level = level
        progress.last_reached_at = utcnow()


def rename_pet(db: Session, student: Student, name: str) -> dict:
    pet = ensure_active_pet(db, student)
    pet.name = name.strip()[:20]
    student.updated_at = utcnow()
    db.flush()
    return {"student": student_to_dict(db, student)}


def switch_pet(db: Session, student: Student, target_species: str, pet_name: str = "") -> dict:
    """成长满 90 才能毕业换宠：旧宠进荣誉区，新宠起名入住。"""
    pet = ensure_active_pet(db, student)
    if target_species not in SPECIES_NAMES:
        raise AppError(422, "INVALID_SPECIES", "不支持的宠物物种。")
    if target_species == pet.species:
        raise AppError(409, "SAME_SPECIES", "已经是这位伙伴啦。")
    if pet.growth < 90:
        raise AppError(409, "PET_SWITCH_NOT_READY", "当前宠物成长满 90 毕业后才能迎接新伙伴。")
    levels = progress_map(db, student.id)
    if target_species in DIVINE_SPECIES and not divine_unlocked(levels):
        raise AppError(403, "DIVINE_LOCKED", "任意一只普通宠物毕业，就能解锁青龙。")
    previous = pet.species
    pet.status = "graduated"
    pet.graduated_at = utcnow()
    pet.best_level = 5
    new_pet = PetInstance(
        student_id=student.id,
        species=target_species,
        name=(pet_name or "").strip()[:20],
        status="active",
        growth=0,
        best_level=1,
        created_at=utcnow(),
    )
    db.add(new_pet)
    student.species = target_species
    student.score = 0
    student.updated_at = utcnow()
    db.flush()
    ensure_progress(db, student.id, target_species)
    db.flush()
    return {
        "student": student_to_dict(db, student),
        "previous_species": previous,
        "previous_species_name": SPECIES_NAMES.get(previous, previous),
        "previous_best_level": 5,
        "graduated": True,
        "message": "毕业啦！旧伙伴住进荣誉区，新伙伴已经入住。",
    }


def _pet_to_dict(pet: PetInstance) -> dict:
    return {
        "id": pet.id,
        "species": pet.species,
        "species_name": SPECIES_NAMES.get(pet.species, pet.species),
        "name": pet.name,
        "status": pet.status,
        "growth": pet.growth,
        "level": level_from_growth(pet.growth),
        "best_level": pet.best_level,
        "created_at": pet.created_at,
        "graduated_at": pet.graduated_at,
    }


def collection_for_student(db: Session, student: Student) -> dict:
    """伙伴相册：当前伙伴 + 毕业荣誉区 + 物种图鉴 + 性格标签。"""
    levels = progress_map(db, student.id)
    unlocked = divine_unlocked(levels)
    pet = ensure_active_pet(db, student)
    instances = db.scalars(
        select(PetInstance)
        .where(PetInstance.student_id == student.id)
        .order_by(PetInstance.id)
    ).all()
    reasons = db.scalars(
        select(ScoreEvent.reason).where(
            ScoreEvent.student_id == student.id,
            ScoreEvent.delta > 0,
            ScoreEvent.undone_at.is_(None),
        )
    ).all()
    items = []
    for entry in SPECIES_CATALOG:
        sp = entry["id"]
        items.append(
            {
                "species": sp,
                "name": entry["name"],
                "type": entry["type"],
                "best_level": levels.get(sp, 0),
                "is_current": sp == pet.species,
                "unlocked": unlocked if sp in DIVINE_SPECIES else True,
            }
        )
    return {
        "student_id": student.id,
        "current_species": pet.species,
        "current_pet": _pet_to_dict(pet),
        "graduated_pets": [_pet_to_dict(p) for p in instances if p.status == "graduated"],
        "personality_tags": personality_tags(list(reasons)),
        "can_switch_pet": pet.growth >= 90,
        "divine_unlocked": unlocked,
        "items": items,
    }
