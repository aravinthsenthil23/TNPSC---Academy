"""Persist the automatic retry schedule for mock-test verification."""

from alembic import op
import sqlalchemy as sa

revision = "0015_verification_retry"
down_revision = "0014_document_mock_tests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("mock_tests", sa.Column("verification_retry_at", sa.DateTime(), nullable=True))
    op.add_column("mock_tests", sa.Column("verification_retry_count", sa.Integer(), server_default="0", nullable=False))


def downgrade() -> None:
    op.drop_column("mock_tests", "verification_retry_count")
    op.drop_column("mock_tests", "verification_retry_at")
