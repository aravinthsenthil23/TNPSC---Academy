"""Preserve source OCR payloads on imported TNPSC questions."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0013_question_import_source"
down_revision: Union[str, None] = "0012_tnpsc_scraper"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("tnpsc_questions", sa.Column("raw_import_data", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("tnpsc_questions", "raw_import_data")
