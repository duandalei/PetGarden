"""基线 schema：与旧版 create_all 的 5 张表完全一致。

旧库接管路径：已有表、无 alembic_version 时先 stamp 本 revision 再 upgrade，
数据一行不动（见 services/database.py）。

Revision ID: 0001_baseline
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SPECIES_CHECK = "species IN ('cat','dog','rabbit','panda','fox','dragon')"


def upgrade() -> None:
    op.create_table(
        "settings",
        sa.Column("key", sa.String(), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.String(32), nullable=False),
    )
    op.create_table(
        "classes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(30), nullable=False),
        sa.Column("grade", sa.String(30), nullable=True),
        sa.Column("color", sa.String(20), nullable=False, server_default="moss"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("updated_at", sa.String(32), nullable=False),
    )
    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "class_id",
            sa.Integer(),
            sa.ForeignKey("classes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(20), nullable=False),
        sa.Column("student_no", sa.String(20), nullable=True),
        sa.Column("seat_no", sa.Integer(), nullable=True),
        sa.Column("score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("species", sa.String(10), nullable=False),
        sa.Column("is_present", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("last_picked_at", sa.String(32), nullable=True),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("updated_at", sa.String(32), nullable=False),
        sa.CheckConstraint("score BETWEEN 0 AND 100", name="ck_students_score"),
        sa.CheckConstraint(SPECIES_CHECK, name="ck_students_species"),
        sa.CheckConstraint("is_present IN (0, 1)", name="ck_students_present"),
    )
    op.create_index("idx_students_class_score", "students", ["class_id", "score"])
    op.create_index("idx_students_class_seat", "students", ["class_id", "seat_no"])
    op.create_index(
        "uq_students_class_no",
        "students",
        ["class_id", "student_no"],
        unique=True,
        sqlite_where=sa.text("student_no IS NOT NULL AND student_no <> ''"),
    )
    op.create_table(
        "pet_progress",
        sa.Column(
            "student_id",
            sa.Integer(),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("species", sa.String(10), primary_key=True),
        sa.Column("best_level", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_reached_at", sa.String(32), nullable=False),
        sa.Column("last_reached_at", sa.String(32), nullable=False),
        sa.CheckConstraint("best_level BETWEEN 1 AND 5", name="ck_progress_best"),
        sa.CheckConstraint(SPECIES_CHECK, name="ck_progress_species"),
    )
    op.create_table(
        "score_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "class_id",
            sa.Integer(),
            sa.ForeignKey("classes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.Integer(),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("delta", sa.Integer(), nullable=False),
        sa.Column("score_before", sa.Integer(), nullable=False),
        sa.Column("score_after", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(60), nullable=True),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("undone_at", sa.String(32), nullable=True),
        sa.CheckConstraint("delta BETWEEN -5 AND 5 AND delta <> 0", name="ck_events_delta"),
        sa.CheckConstraint("score_before BETWEEN 0 AND 100", name="ck_events_before"),
        sa.CheckConstraint("score_after BETWEEN 0 AND 100", name="ck_events_after"),
    )
    op.create_index(
        "idx_events_class_id", "score_events", ["class_id", sa.text("id DESC")]
    )
    op.create_index(
        "idx_events_student_id", "score_events", ["student_id", sa.text("id DESC")]
    )


def downgrade() -> None:
    op.drop_index("idx_events_student_id", table_name="score_events")
    op.drop_index("idx_events_class_id", table_name="score_events")
    op.drop_table("score_events")
    op.drop_table("pet_progress")
    op.drop_index("uq_students_class_no", table_name="students")
    op.drop_index("idx_students_class_seat", table_name="students")
    op.drop_index("idx_students_class_score", table_name="students")
    op.drop_table("students")
    op.drop_table("classes")
    op.drop_table("settings")
