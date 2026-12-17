"""P2 班级生态 + P3 学期归档：小组/周事件/花园元素/荣誉表与归档字段。

旧数据零丢失：只新增表与可空列，不改既有数据；迁移前备份沿用 P0 机制。

Revision ID: 0003_ecology_archive
Revises: 0002_dual_track_pets
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_ecology_archive"
down_revision: str | None = "0002_dual_track_pets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    class_cols = {c["name"] for c in inspector.get_columns("classes")}
    if "archived_at" not in class_cols:
        op.add_column("classes", sa.Column("archived_at", sa.String(32), nullable=True))

    if "groups" not in inspector.get_table_names():
        op.create_table(
            "groups",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "class_id",
                sa.Integer(),
                sa.ForeignKey("classes.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("name", sa.String(20), nullable=False),
            sa.Column("color", sa.String(20), nullable=False, server_default="moss"),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.String(32), nullable=False),
            sa.Column("updated_at", sa.String(32), nullable=False),
        )
        op.create_index("idx_groups_class", "groups", ["class_id", "sort_order"])

    student_cols = {c["name"] for c in inspector.get_columns("students")}
    with op.batch_alter_table("students") as batch:
        if "group_id" not in student_cols:
            batch.add_column(
                sa.Column(
                    "group_id",
                    sa.Integer(),
                    sa.ForeignKey("groups.id", ondelete="SET NULL", name="fk_students_group"),
                    nullable=True,
                )
            )
        if "seat_row" not in student_cols:
            batch.add_column(sa.Column("seat_row", sa.Integer(), nullable=True))
        if "seat_col" not in student_cols:
            batch.add_column(sa.Column("seat_col", sa.Integer(), nullable=True))

    tables = set(inspector.get_table_names())
    if "weekly_events" not in tables:
        op.create_table(
            "weekly_events",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "class_id",
                sa.Integer(),
                sa.ForeignKey("classes.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("week_start", sa.String(10), nullable=False),
            sa.Column("template_id", sa.String(20), nullable=False),
            sa.Column("swaps_used", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("disabled", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("completed_at", sa.String(32), nullable=True),
            sa.Column("created_at", sa.String(32), nullable=False),
            sa.Column("updated_at", sa.String(32), nullable=False),
        )
        op.create_index(
            "uq_weekly_events_class_week",
            "weekly_events",
            ["class_id", "week_start"],
            unique=True,
        )
    if "garden_elements" not in tables:
        op.create_table(
            "garden_elements",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "class_id",
                sa.Integer(),
                sa.ForeignKey("classes.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("element_key", sa.String(20), nullable=False),
            sa.Column("level", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("updated_at", sa.String(32), nullable=False),
        )
        op.create_index(
            "uq_garden_elements_class_key",
            "garden_elements",
            ["class_id", "element_key"],
            unique=True,
        )
    if "honors" not in tables:
        op.create_table(
            "honors",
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
            sa.Column("week_start", sa.String(10), nullable=False),
            sa.Column("category", sa.String(20), nullable=False),
            sa.Column("title", sa.String(20), nullable=False),
            sa.Column("created_at", sa.String(32), nullable=False),
        )
        op.create_index("idx_honors_class_week", "honors", ["class_id", "week_start"])


def downgrade() -> None:
    op.drop_index("idx_honors_class_week", table_name="honors")
    op.drop_table("honors")
    op.drop_index("uq_garden_elements_class_key", table_name="garden_elements")
    op.drop_table("garden_elements")
    op.drop_index("uq_weekly_events_class_week", table_name="weekly_events")
    op.drop_table("weekly_events")
    with op.batch_alter_table("students") as batch:
        batch.drop_column("seat_col")
        batch.drop_column("seat_row")
        batch.drop_column("group_id")
    op.drop_index("idx_groups_class", table_name="groups")
    op.drop_table("groups")
    op.drop_column("classes", "archived_at")
