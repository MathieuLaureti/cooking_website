"""Drop match_checker QA review and run tables."""

from typing import Sequence, Union

from alembic import op

revision: str = "i4d0e5f26b33"
down_revision: Union[str, Sequence[str], None] = "h3c9d4e15a22"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("ix_match_checker_review_pending_one", table_name="match_checker_review")
    op.drop_index("ix_match_checker_review_match_checker_id", table_name="match_checker_review")
    op.drop_table("match_checker_review")
    op.drop_table("match_checker_qa_run")


def downgrade() -> None:
    raise NotImplementedError("QA tables removed; restore from h3c9d4e15a22 if needed")