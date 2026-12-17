from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SPECIES_CHECK = "species IN ('cat','dog','rabbit','panda','fox','dragon')"


class Base(DeclarativeBase):
    pass


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(String(32))


class Class(Base):
    __tablename__ = "classes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(30))
    grade: Mapped[str | None] = mapped_column(String(30), nullable=True)
    color: Mapped[str] = mapped_column(String(20), default="moss")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # P3 学期归档：非空即只读，数据完整保留可查
    archived_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32))
    updated_at: Mapped[str] = mapped_column(String(32))


class Group(Base):
    """小组（P2 栖息地）：固定座位序排列，不按进度排序、不排名。"""

    __tablename__ = "groups"
    __table_args__ = (Index("idx_groups_class", "class_id", "sort_order"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(20))
    color: Mapped[str] = mapped_column(String(20), default="moss")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(32))
    updated_at: Mapped[str] = mapped_column(String(32))


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_students_score"),
        CheckConstraint(SPECIES_CHECK, name="ck_students_species"),
        CheckConstraint("is_present IN (0, 1)", name="ck_students_present"),
        Index("idx_students_class_score", "class_id", "score"),
        Index("idx_students_class_seat", "class_id", "seat_no"),
        Index(
            "uq_students_class_no",
            "class_id",
            "student_no",
            unique=True,
            sqlite_where=text("student_no IS NOT NULL AND student_no <> ''"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(20))
    student_no: Mapped[str | None] = mapped_column(String(20), nullable=True)
    seat_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score: Mapped[int] = mapped_column(Integer, default=0)
    species: Mapped[str] = mapped_column(String(10))
    is_present: Mapped[int] = mapped_column(Integer, default=1)
    last_picked_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # P2：所属小组与座位图坐标（行/列，1 起；空 = 未排座位图）
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("groups.id", ondelete="SET NULL"), nullable=True
    )
    seat_row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    seat_col: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32))
    updated_at: Mapped[str] = mapped_column(String(32))


class PetProgress(Base):
    __tablename__ = "pet_progress"
    __table_args__ = (
        CheckConstraint("best_level BETWEEN 1 AND 5", name="ck_progress_best"),
        CheckConstraint(SPECIES_CHECK, name="ck_progress_species"),
    )

    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    species: Mapped[str] = mapped_column(String(10), primary_key=True)
    best_level: Mapped[int] = mapped_column(Integer, default=1)
    first_reached_at: Mapped[str] = mapped_column(String(32))
    last_reached_at: Mapped[str] = mapped_column(String(32))


class PetInstance(Base):
    """宠物实例（P1）：一只被起名、有成长与毕业状态的伙伴。

    学生同一时刻至多一只 active；毕业（成长满 90 后换宠）转 graduated
    进荣誉区/伙伴相册，永不删除。
    """

    __tablename__ = "pet_instances"
    __table_args__ = (
        CheckConstraint(SPECIES_CHECK, name="ck_pet_instances_species"),
        CheckConstraint("status IN ('active','graduated')", name="ck_pet_instances_status"),
        CheckConstraint("growth BETWEEN 0 AND 90", name="ck_pet_instances_growth"),
        Index("idx_pet_instances_student", "student_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE")
    )
    species: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(20), default="")
    status: Mapped[str] = mapped_column(String(12), default="active")
    growth: Mapped[int] = mapped_column(Integer, default=0)
    best_level: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[str] = mapped_column(String(32))
    graduated_at: Mapped[str | None] = mapped_column(String(32), nullable=True)


class ScoreEvent(Base):
    __tablename__ = "score_events"
    __table_args__ = (
        CheckConstraint("delta BETWEEN -5 AND 5 AND delta <> 0", name="ck_events_delta"),
        Index("idx_events_class_id", "class_id", text("id DESC")),
        Index("idx_events_student_id", "student_id", text("id DESC")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"))
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"))
    delta: Mapped[int] = mapped_column(Integer)
    score_before: Mapped[int] = mapped_column(Integer)
    score_after: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(String(60), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32))
    undone_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # P1 双轨：本次事件实际增加的成长值（减分恒 0）与所属宠物实例
    growth_gain: Mapped[int] = mapped_column(Integer, default=0)
    pet_instance_id: Mapped[int | None] = mapped_column(
        ForeignKey("pet_instances.id", ondelete="SET NULL"), nullable=True
    )

class WeeklyEvent(Base):
    """周事件实例（P2）：每周一按确定性轮换自动开启，教师零配置。

    可换一个（每周限 2 次）或关闭；完成时记录 completed_at 并
    给花园累积对应场景元素（garden_elements），同元素重复完成升级。
    """

    __tablename__ = "weekly_events"
    __table_args__ = (
        Index("uq_weekly_events_class_week", "class_id", "week_start", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"))
    week_start: Mapped[str] = mapped_column(String(10))  # 本地周一日期 YYYY-MM-DD
    template_id: Mapped[str] = mapped_column(String(20))
    swaps_used: Mapped[int] = mapped_column(Integer, default=0)
    disabled: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32))
    updated_at: Mapped[str] = mapped_column(String(32))


class GardenElement(Base):
    """花园场景元素（P2）：周事件完成累积，学期集体记忆。"""

    __tablename__ = "garden_elements"
    __table_args__ = (
        Index("uq_garden_elements_class_key", "class_id", "element_key", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"))
    element_key: Mapped[str] = mapped_column(String(20))
    level: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[str] = mapped_column(String(32))


class Honor(Base):
    """周五仪式荣誉记录（P2）：只记获得过什么，不累计成可比较总分。

    用于轮换防垄断与学期覆盖率追踪（保证每个学生轮到上台）。
    """

    __tablename__ = "honors"
    __table_args__ = (Index("idx_honors_class_week", "class_id", "week_start"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"))
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"))
    week_start: Mapped[str] = mapped_column(String(10))
    category: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[str] = mapped_column(String(32))
