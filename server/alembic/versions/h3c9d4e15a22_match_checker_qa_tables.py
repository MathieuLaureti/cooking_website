"""Add match_checker QA run and review tables."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "h3c9d4e15a22"
down_revision: Union[str, Sequence[str], None] = "g2b8c3e04f11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "match_checker_qa_run",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("status", sa.String(16), server_default="queued", nullable=False),
        sa.Column("use_laya", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("force_rescan", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=True),
        sa.Column("queued_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("pipeline_layer", sa.String(32), nullable=True),
        sa.Column("layer_current", sa.Integer(), nullable=True),
        sa.Column("layer_total", sa.Integer(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "match_checker_review",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("match_checker_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("snippet", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column("suggested_action", sa.String(32), nullable=False),
        sa.Column("source_layer", sa.String(16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("probabilities", postgresql.JSONB(), nullable=True),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["match_checker_id"],
            ["match_checker.id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_match_checker_review_match_checker_id",
        "match_checker_review",
        ["match_checker_id"],
    )
    op.create_index(
        "ix_match_checker_review_pending_one",
        "match_checker_review",
        ["match_checker_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index("ix_match_checker_review_pending_one", table_name="match_checker_review")
    op.drop_index("ix_match_checker_review_match_checker_id", table_name="match_checker_review")
    op.drop_table("match_checker_review")
    op.drop_table("match_checker_qa_run")