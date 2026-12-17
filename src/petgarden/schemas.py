"""Pydantic 请求/响应模型。"""

from pydantic import BaseModel, Field, field_validator


class ClassIn(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    grade: str | None = Field(default=None, max_length=30)
    color: str | None = Field(default=None, max_length=20)


class ClassPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=30)
    grade: str | None = Field(default=None, max_length=30)
    color: str | None = Field(default=None, max_length=20)
    sort_order: int | None = None


class ClassDeleteIn(BaseModel):
    confirm_name: str


class StudentIn(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    student_no: str | None = Field(default=None, max_length=20)
    seat_no: int | None = Field(default=None, ge=1, le=99)
    species: str | None = None
    pet_name: str | None = Field(default=None, max_length=20)

    @field_validator("student_no")
    @classmethod
    def _strip_no(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        return v or None


class StudentPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=20)
    student_no: str | None = Field(default=None, max_length=20)
    seat_no: int | None = Field(default=None, ge=1, le=99)
    is_present: bool | None = None
    group_id: int | None = Field(default=None, ge=0)  # 0 = 移出小组
    seat_row: int | None = Field(default=None, ge=0, le=20)  # 0 = 清除座位图坐标
    seat_col: int | None = Field(default=None, ge=0, le=20)


class BulkIn(BaseModel):
    text: str = Field(max_length=20000)
    preview: bool = True


class ScoreIn(BaseModel):
    delta: int = Field(ge=-5, le=5)
    reason: str | None = Field(default=None, max_length=60)

    @field_validator("delta")
    @classmethod
    def _nonzero(cls, v: int) -> int:
        if v == 0:
            raise ValueError("delta 不能为 0")
        return v


class SwitchPetIn(BaseModel):
    species: str
    pet_name: str | None = Field(default=None, max_length=20)


class RenamePetIn(BaseModel):
    name: str = Field(min_length=1, max_length=20)


class RollcallIn(BaseModel):
    mode: str = Field(default="fair", pattern="^(fair|random)$")
    exclude_absent: bool = True


class ClassSortIn(BaseModel):
    class_id: int
    sort: str = Field(pattern="^(seat|name)$")


class SettingsPatch(BaseModel):
    motion_pref: str | None = Field(default=None, pattern="^(system|reduced)$")
    display_sort: str | None = Field(default=None, pattern="^(seat)$")
    # 界面偏好存数据库 settings（随 U 盘走），不再用浏览器 localStorage
    last_class_id: int | None = None
    class_sort: ClassSortIn | None = None
    # 第二备份提醒：导出后记时间 / 忽略后延后一周
    backup_reminder_dismissed_until: str | None = Field(default=None, max_length=32)


class RestoreIn(BaseModel):
    filename: str = Field(min_length=1, max_length=120)


class ImportIn(BaseModel):
    confirm: str
    backup: dict

class GroupIn(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    color: str | None = Field(default=None, max_length=20)


class GroupPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=20)
    color: str | None = Field(default=None, max_length=20)
    sort_order: int | None = None


class AutoGroupIn(BaseModel):
    group_count: int = Field(ge=1, le=12)


class AssignGroupIn(BaseModel):
    student_id: int
    group_id: int | None = None


class BatchScoreIn(BaseModel):
    scope: str = Field(pattern="^(class|group)$")
    group_id: int | None = None
    delta: int = Field(default=1, ge=1, le=2)
    reason: str | None = Field(default=None, max_length=60)


class BatchUndoIn(BaseModel):
    event_ids: list[int] = Field(max_length=200)


class FairnessDismissIn(BaseModel):
    key: str = Field(min_length=1, max_length=60)


class NewTermIn(BaseModel):
    name: str | None = Field(default=None, max_length=30)
    grade: str | None = Field(default=None, max_length=30)
    carry_students: bool = True
    archive_old: bool = True
