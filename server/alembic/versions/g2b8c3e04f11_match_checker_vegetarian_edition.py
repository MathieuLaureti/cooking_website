"""Add vegetarian edition flag and extra attributes on match_checker."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "g2b8c3e04f11"
down_revision: Union[str, Sequence[str], None] = "f8a2c1d93e04"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "match_checker",
        sa.Column("vegetarian", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "match_checker",
        sa.Column(
            "attributes",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
    )
    op.create_index(
        "ix_match_checker_vegetarian_title",
        "match_checker",
        ["vegetarian", "title"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_match_checker_vegetarian_title", table_name="match_checker")
    op.drop_column("match_checker", "attributes")
    op.drop_column("match_checker", "vegetarian")