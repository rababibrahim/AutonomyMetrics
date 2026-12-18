"""Initial tables for evaluation runs and observations.

Revision ID: 0001_initial_schema
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "evaluation_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("dataset_name", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "observations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("scene_id", sa.String(length=120), nullable=False),
        sa.Column("condition", sa.String(length=40), nullable=False),
        sa.Column("true_positives", sa.Integer(), nullable=False),
        sa.Column("false_positives", sa.Integer(), nullable=False),
        sa.Column("false_negatives", sa.Integer(), nullable=False),
        sa.CheckConstraint("true_positives >= 0", name="ck_observation_tp_nonnegative"),
        sa.CheckConstraint("false_positives >= 0", name="ck_observation_fp_nonnegative"),
        sa.CheckConstraint("false_negatives >= 0", name="ck_observation_fn_nonnegative"),
        sa.ForeignKeyConstraint(["run_id"], ["evaluation_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "scene_id", name="uq_observation_run_scene"),
    )
    op.create_index("ix_observation_run_condition", "observations", ["run_id", "condition"])


def downgrade() -> None:
    op.drop_index("ix_observation_run_condition", table_name="observations")
    op.drop_table("observations")
    op.drop_table("evaluation_runs")
