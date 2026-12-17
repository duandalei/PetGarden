"""P1 双轨与宠物实例：pet_instances 表 + 事件成长字段。

旧数据零丢失：每名学生按当前物种生成一只 active 宠物实例，
成长值由旧 score 按比例换算（score*90/100，保等级大体不变）；
pet_progress 中非当前物种且 best_level=5 的生成 graduated 实例进荣誉区。
score_events 的 score_before/after 改为本周表现口径（可为负），
用 batch 模式重建表去掉 0-100 检查约束，数据原样保留。

Revision ID: 0002_dual_track_pets
Revises: 0001_baseline
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_dual_track_pets"
down_revision: str | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SPECIES_CHECK = "species IN ('cat','dog','rabbit','panda','fox','dragon')"


def upgrade() -> None:
    op.create_table(
        "pet_instances",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "student_id",
            sa.Integer(),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("species", sa.String(10), nullable=False),
        sa.Column("name", sa.String(20), nullable=False, server_default=""),
        sa.Column("status", sa.String(12), nullable=False, server_default="active"),
        sa.Column("growth", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("best_level", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("graduated_at", sa.String(32), nullable=True),
        sa.CheckConstraint(SPECIES_CHECK, name="ck_pet_instances_species"),
        sa.CheckConstraint(
            "status IN ('active','graduated')", name="ck_pet_instances_status"
        ),
        sa.CheckConstraint("growth BETWEEN 0 AND 90", name="ck_pet_instances_growth"),
    )
    op.create_index(
        "idx_pet_instances_student", "pet_instances", ["student_id", "status"]
    )

    conn = op.get_bind()
    students = conn.execute(
        sa.text("SELECT id, species, score, created_at FROM students")
    ).fetchall()
    # 兼容两种旧结构：基线 best_level/last_reached_at 与更早期 level/updated_at
    pp_cols = {c["name"] for c in sa.inspect(conn).get_columns("pet_progress")}
    best_col = "best_level" if "best_level" in pp_cols else "level"
    time_col = "last_reached_at" if "last_reached_at" in pp_cols else "updated_at"
    progress = conn.execute(
        sa.text(f"SELECT student_id, species, {best_col}, {time_col} FROM pet_progress")
    ).fetchall()
    best_map = {(r[0], r[1]): (r[2], r[3]) for r in progress}

    def level_of(growth: int) -> int:
        level = 1
        for idx, threshold in enumerate([0, 15, 35, 60, 90], start=1):
            if growth >= threshold:
                level = idx
        return level

    def growth_of_legacy(score: int) -> int:
        """旧 0-100 积分 -> 新成长值，保留旧等级边界（20/40/60/80）。

        旧 L5（>=80）映射到 90，保持毕业换宠资格不变。
        """
        value = max(0, min(100, int(score or 0)))
        if value >= 80:
            return 90
        if value >= 60:
            return 60 + round((value - 60) * 29 / 19)
        if value >= 40:
            return 35 + round((value - 40) * 24 / 19)
        if value >= 20:
            return 15 + (value - 20)
        return round(value * 14 / 19)

    insert = sa.text(
        "INSERT INTO pet_instances "
        "(student_id, species, name, status, growth, best_level, created_at, graduated_at) "
        "VALUES (:sid, :species, '', :status, :growth, :best, :created, :graduated)"
    )
    for sid, species, score, created_at in students:
        growth = growth_of_legacy(score)
        best, _ = best_map.get((sid, species), (level_of(growth), None))
        conn.execute(
            insert,
            {
                "sid": sid,
                "species": species,
                "status": "active",
                "growth": growth,
                "best": max(best, level_of(growth)),
                "created": created_at,
                "graduated": None,
            },
        )
    current = {sid: species for sid, species, _s, _c in students}
    for (sid, species), (best, last_at) in best_map.items():
        if current.get(sid) == species or best < 5:
            continue
        conn.execute(
            insert,
            {
                "sid": sid,
                "species": species,
                "status": "graduated",
                "growth": 90,
                "best": 5,
                "created": last_at,
                "graduated": last_at,
            },
        )

    existing_checks = {
        c["name"]
        for c in sa.inspect(conn).get_check_constraints("score_events")
        if c.get("name")
    }
    with op.batch_alter_table("score_events") as batch:
        for name in ("ck_events_before", "ck_events_after", "ck_event_scores"):
            if name in existing_checks:
                batch.drop_constraint(name, type_="check")
        batch.add_column(
            sa.Column("growth_gain", sa.Integer(), nullable=False, server_default="0")
        )
        batch.add_column(
            sa.Column(
                "pet_instance_id",
                sa.Integer(),
                sa.ForeignKey("pet_instances.id", ondelete="SET NULL", name="fk_events_pet_instance"),
                nullable=True,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("score_events") as batch:
        batch.drop_column("pet_instance_id")
        batch.drop_column("growth_gain")
    op.drop_index("idx_pet_instances_student", table_name="pet_instances")
    op.drop_table("pet_instances")
