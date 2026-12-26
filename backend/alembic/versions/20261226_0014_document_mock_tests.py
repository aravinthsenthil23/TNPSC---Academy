"""Add the document-to-mock-test workspace without dropping historical records."""

from alembic import op
import sqlalchemy as sa

revision = "0014_document_mock_tests"
down_revision = "0013_question_import_source"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('documents',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('filename', sa.String(length=255), nullable=False),
    sa.Column('sha256', sa.String(length=64), nullable=False),
    sa.Column('mime_type', sa.String(length=32), nullable=False),
    sa.Column('file_size_bytes', sa.Integer(), nullable=False),
    sa.Column('page_count', sa.Integer(), nullable=False),
    sa.Column('storage_path', sa.Text(), nullable=False),
    sa.Column('extraction_status', sa.String(length=16), nullable=False),
    sa.Column('processed_pages', sa.Integer(), nullable=False),
    sa.Column('total_pages', sa.Integer(), nullable=False),
    sa.Column('extracted_count', sa.Integer(), nullable=False),
    sa.Column('missing_numbers_json', sa.JSON(), nullable=False),
    sa.Column('warnings_json', sa.JSON(), nullable=False),
    sa.Column('error_message', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_documents_extraction_status'), 'documents', ['extraction_status'], unique=False)
    op.create_table('mock_test_research_cache',
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('result', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('key')
    )
    op.create_table('extracted_questions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('document_id', sa.Uuid(), nullable=False),
    sa.Column('question_number', sa.Integer(), nullable=False),
    sa.Column('section_title', sa.Text(), nullable=True),
    sa.Column('question_text', sa.Text(), nullable=False),
    sa.Column('options_json', sa.JSON(), nullable=False),
    sa.Column('page_number', sa.Integer(), nullable=True),
    sa.Column('extraction_confidence', sa.Double(), nullable=True),
    sa.Column('needs_review', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('document_id', 'question_number')
    )
    op.create_table('mock_tests',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('document_id', sa.Uuid(), nullable=False),
    sa.Column('title', sa.String(length=255), nullable=False),
    sa.Column('total_questions', sa.Integer(), nullable=False),
    sa.Column('duration_seconds', sa.Integer(), nullable=False),
    sa.Column('deadline_at', sa.DateTime(), nullable=True),
    sa.Column('paused_seconds', sa.Integer(), nullable=True),
    sa.Column('status', sa.String(length=24), nullable=False),
    sa.Column('started_at', sa.DateTime(), nullable=False),
    sa.Column('submitted_at', sa.DateTime(), nullable=True),
    sa.Column('evaluated_count', sa.Integer(), nullable=False),
    sa.Column('score_correct', sa.Integer(), nullable=False),
    sa.Column('score_incorrect', sa.Integer(), nullable=False),
    sa.Column('score_unanswered', sa.Integer(), nullable=False),
    sa.Column('score_unverified', sa.Integer(), nullable=False),
    sa.Column('accuracy_percentage', sa.Double(), nullable=False),
    sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_mock_tests_deadline_at'), 'mock_tests', ['deadline_at'], unique=False)
    op.create_index(op.f('ix_mock_tests_document_id'), 'mock_tests', ['document_id'], unique=False)
    op.create_index(op.f('ix_mock_tests_status'), 'mock_tests', ['status'], unique=False)
    op.create_table('mock_test_responses',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('mock_test_id', sa.Uuid(), nullable=False),
    sa.Column('question_id', sa.Uuid(), nullable=False),
    sa.Column('selected_option', sa.String(length=1), nullable=True),
    sa.Column('marked_for_review', sa.Boolean(), nullable=False),
    sa.Column('correct_option', sa.String(length=1), nullable=True),
    sa.Column('is_correct', sa.Boolean(), nullable=True),
    sa.Column('verification_status', sa.String(length=24), nullable=False),
    sa.Column('confidence', sa.Double(), nullable=True),
    sa.Column('explanation', sa.Text(), nullable=True),
    sa.Column('sources_json', sa.JSON(), nullable=False),
    sa.Column('search_query', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['mock_test_id'], ['mock_tests.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['question_id'], ['extracted_questions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('mock_test_id', 'question_id')
    )


def downgrade() -> None:
    op.drop_table('mock_test_responses')
    op.drop_index(op.f('ix_mock_tests_status'), table_name='mock_tests')
    op.drop_index(op.f('ix_mock_tests_document_id'), table_name='mock_tests')
    op.drop_index(op.f('ix_mock_tests_deadline_at'), table_name='mock_tests')
    op.drop_table('mock_tests')
    op.drop_table('extracted_questions')
    op.drop_table('mock_test_research_cache')
    op.drop_index(op.f('ix_documents_extraction_status'), table_name='documents')
    op.drop_table('documents')
