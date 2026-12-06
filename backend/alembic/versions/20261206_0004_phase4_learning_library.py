"""Phase 4: Structured Study Materials, PYQ Papers, Answer Keys, Flashcards & Student Learning Library.

Revision ID: 0004_phase4_learning_library
Revises: 0003_phase3_syllabus_kb_rag
Create Date: 2026-12-06

"""

from collections.abc import Sequence
from datetime import datetime, timezone
import uuid

from alembic import op
import sqlalchemy as sa

revision: str = "0004_phase4_learning_library"
down_revision: str | Sequence[str] | None = "0003_phase3_syllabus_kb_rag"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_LEARNING_CATEGORIES = [
    ("DETAILED_NOTES", "Detailed Study Notes", "விரிவான பாடக் குறிப்புகள்", 1),
    ("SHORT_NOTES", "Short Notes", "சுருக்கக் குறிப்புகள்", 2),
    ("QUICK_REVISION", "Quick Revision Notes", "விரைவுத் திருப்புதல் குறிப்புகள்", 3),
    ("DEFINITIONS", "Important Definitions", "முக்கிய வரையறைகள்", 4),
    ("KEY_FACTS", "Key Facts", "முக்கியத் தகவல்கள்", 5),
    ("IMPORTANT_DATES", "Important Dates", "முக்கியத் தேதிகள்", 6),
    ("HISTORICAL_TIMELINES", "Historical Timelines", "வரலாற்று காலவரிசை", 7),
    ("MATH_FORMULAS", "Mathematical Formulas", "கணித சூத்திரங்கள்", 8),
    ("TABLES_COMPARISONS", "Tables and Comparisons", "அட்டவணைகள் மற்றும் ஒப்பீடுகள்", 9),
    ("DIAGRAMS", "Diagrams", "வரைபடங்கள்", 10),
    ("FAQS", "Frequently Asked Questions", "அடிக்கடி கேட்கப்படும் கேள்விகள்", 11),
    ("PREVIOUS_YEAR_QUESTIONS", "Previous Year Questions", "முந்தைய ஆண்டு வினாக்கள்", 12),
    ("PRACTICE_QUESTIONS", "Practice Questions", "பயிற்சி வினாக்கள்", 13),
    ("FLASHCARDS", "Flashcards", "நினைவூட்டல் அட்டைகள்", 14),
    ("CHAPTER_SUMMARIES", "Chapter Summaries", "பாடச் சுருக்கங்கள்", 15),
    ("REFERENCE_DOCUMENTS", "Reference Documents", "மேற்கோள் ஆவணங்கள்", 16),
    ("DOWNLOADABLE_RESOURCES", "Downloadable Study Resources", "பதிவிறக்கக்கூடிய பாட வளங்கள்", 17),
]


def upgrade() -> None:
    # 1. Learning Content Categories
    op.create_table(
        "learning_content_categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("name_en", sa.String(length=150), nullable=False),
        sa.Column("name_ta", sa.String(length=150), nullable=False),
        sa.Column("description_en", sa.Text(), nullable=True),
        sa.Column("description_ta", sa.Text(), nullable=True),
        sa.Column("default_sections", sa.JSON(), nullable=True),
        sa.Column("is_system_default", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_learning_content_categories_code", "learning_content_categories", ["code"])

    # 2. Study Materials & Version History
    op.create_table(
        "study_materials",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title_en", sa.String(length=300), nullable=False),
        sa.Column("title_ta", sa.String(length=300), nullable=True),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("unit_id", sa.Uuid(), nullable=True),
        sa.Column("topic_id", sa.Uuid(), nullable=True),
        sa.Column("subtopic_id", sa.Uuid(), nullable=True),
        sa.Column("content_type", sa.String(length=60), nullable=False),
        sa.Column("difficulty_level", sa.String(length=32), nullable=False, server_default="STANDARD"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("publication_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("is_downloadable", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("attachment_storage_path", sa.Text(), nullable=True),
        sa.Column("attachment_mime_type", sa.String(length=120), nullable=True),
        sa.Column("current_published_version_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["subtopic_id"], ["subtopics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["units.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_study_materials_title_en", "study_materials", ["title_en"])
    op.create_index("ix_study_materials_subject_id", "study_materials", ["subject_id"])
    op.create_index("ix_study_materials_unit_id", "study_materials", ["unit_id"])
    op.create_index("ix_study_materials_topic_id", "study_materials", ["topic_id"])
    op.create_index("ix_study_materials_content_type", "study_materials", ["content_type"])
    op.create_index("ix_study_materials_publication_status", "study_materials", ["publication_status"])

    op.create_table(
        "study_material_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("study_material_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("content_en", sa.Text(), nullable=True),
        sa.Column("content_ta", sa.Text(), nullable=True),
        sa.Column("structured_sections", sa.JSON(), nullable=True),
        sa.Column("content_format", sa.String(length=32), nullable=False, server_default="html"),
        sa.Column("generation_method", sa.String(length=40), nullable=False, server_default="MANUAL"),
        sa.Column("generation_mode", sa.String(length=40), nullable=True),
        sa.Column("ai_model", sa.String(length=100), nullable=True),
        sa.Column("ai_metadata", sa.JSON(), nullable=True),
        sa.Column("insufficient_source_flag", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("coverage_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("review_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("published_by", sa.Uuid(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("supersedes_version_id", sa.Uuid(), nullable=True),
        sa.Column("change_description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["published_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["study_material_id"], ["study_materials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("study_material_id", "version_number", name="uq_study_material_ver"),
    )
    op.create_index("ix_study_material_versions_material", "study_material_versions", ["study_material_id"])
    op.create_index("ix_study_material_versions_status", "study_material_versions", ["review_status"])

    op.create_table(
        "study_material_exam_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("study_material_id", sa.Uuid(), nullable=False),
        sa.Column("syllabus_version_id", sa.Uuid(), nullable=False),
        sa.Column("exam_paper_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["exam_paper_id"], ["exam_papers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["study_material_id"], ["study_materials.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["syllabus_version_id"], ["syllabus_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("study_material_id", "syllabus_version_id", "exam_paper_id", name="uq_study_material_syllabus_map"),
    )

    op.create_table(
        "study_material_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("study_material_version_id", sa.Uuid(), nullable=False),
        sa.Column("source_document_id", sa.Uuid(), nullable=True),
        sa.Column("document_version_id", sa.Uuid(), nullable=True),
        sa.Column("document_chunk_id", sa.Uuid(), nullable=True),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("citation_label", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(["document_chunk_id"], ["document_chunks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_version_id"], ["document_versions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_document_id"], ["source_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["study_material_version_id"], ["study_material_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_study_material_sources_ver", "study_material_sources", ["study_material_version_id"])

    # 3. Previous Year Question Papers, Questions, Answer Keys & Explanations
    op.create_table(
        "previous_year_papers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("exam_category_id", sa.Uuid(), nullable=False),
        sa.Column("exam_stage_id", sa.Uuid(), nullable=True),
        sa.Column("exam_paper_id", sa.Uuid(), nullable=True),
        sa.Column("syllabus_version_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("title_ta", sa.String(length=300), nullable=True),
        sa.Column("examination_year", sa.Integer(), nullable=True),
        sa.Column("examination_date", sa.Date(), nullable=True),
        sa.Column("notification_number", sa.String(length=120), nullable=True),
        sa.Column("paper_code", sa.String(length=80), nullable=True),
        sa.Column("paper_type", sa.String(length=40), nullable=False, server_default="OBJECTIVE"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="both"),
        sa.Column("question_count", sa.Integer(), nullable=True),
        sa.Column("total_marks", sa.Integer(), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("source_document_id", sa.Uuid(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("source_authority", sa.String(length=60), nullable=False, server_default="OFFICIAL_TNPSC"),
        sa.Column("validation_report", sa.JSON(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("publication_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("published_by", sa.Uuid(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["exam_category_id"], ["exam_categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["exam_paper_id"], ["exam_papers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["exam_stage_id"], ["exam_stages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["published_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_document_id"], ["source_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["syllabus_version_id"], ["syllabus_versions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_document_id"),
    )
    op.create_index("ix_pyp_exam_cat", "previous_year_papers", ["exam_category_id"])
    op.create_index("ix_pyp_year", "previous_year_papers", ["examination_year"])
    op.create_index("ix_pyp_pub_status", "previous_year_papers", ["publication_status"])

    op.create_table(
        "previous_year_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("previous_year_paper_id", sa.Uuid(), nullable=False),
        sa.Column("original_question_number", sa.Integer(), nullable=False),
        sa.Column("question_type", sa.String(length=40), nullable=False, server_default="MCQ"),
        sa.Column("question_text_en", sa.Text(), nullable=True),
        sa.Column("question_text_ta", sa.Text(), nullable=True),
        sa.Column("original_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("associated_formula", sa.Text(), nullable=True),
        sa.Column("associated_table", sa.JSON(), nullable=True),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.Column("subject_id", sa.Uuid(), nullable=True),
        sa.Column("unit_id", sa.Uuid(), nullable=True),
        sa.Column("topic_id", sa.Uuid(), nullable=True),
        sa.Column("subtopic_id", sa.Uuid(), nullable=True),
        sa.Column("difficulty_level", sa.String(length=32), nullable=False, server_default="STANDARD"),
        sa.Column("marks", sa.Float(), nullable=True),
        sa.Column("similarity_group_key", sa.String(length=120), nullable=True),
        sa.Column("needs_review_flag", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["previous_year_paper_id"], ["previous_year_papers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subtopic_id"], ["subtopics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["units.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("previous_year_paper_id", "original_question_number", name="uq_pyq_paper_question_num"),
    )
    op.create_index("ix_pyq_paper_id", "previous_year_questions", ["previous_year_paper_id"])
    op.create_index("ix_pyq_subject_id", "previous_year_questions", ["subject_id"])
    op.create_index("ix_pyq_topic_id", "previous_year_questions", ["topic_id"])
    op.create_index("ix_pyq_sim_group", "previous_year_questions", ["similarity_group_key"])

    op.create_table(
        "previous_year_question_options",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.Uuid(), nullable=False),
        sa.Column("option_label", sa.String(length=16), nullable=False),
        sa.Column("option_text_en", sa.Text(), nullable=True),
        sa.Column("option_text_ta", sa.Text(), nullable=True),
        sa.Column("option_order", sa.Integer(), nullable=False, server_default="1"),
        sa.ForeignKeyConstraint(["question_id"], ["previous_year_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("question_id", "option_label", name="uq_pyq_option_label"),
    )

    op.create_table(
        "question_media",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.Uuid(), nullable=False),
        sa.Column("media_type", sa.String(length=32), nullable=False, server_default="IMAGE"),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("caption", sa.Text(), nullable=True),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["question_id"], ["previous_year_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "official_answer_keys",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("previous_year_paper_id", sa.Uuid(), nullable=False),
        sa.Column("answer_key_type", sa.String(length=40), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("paper_code_reference", sa.String(length=80), nullable=True),
        sa.Column("examination_date", sa.Date(), nullable=True),
        sa.Column("source_document_id", sa.Uuid(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("scoring_instructions", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["previous_year_paper_id"], ["previous_year_papers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_document_id"], ["source_documents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("previous_year_paper_id", "answer_key_type", "version_number", name="uq_paper_answer_key_ver"),
    )

    op.create_table(
        "official_answer_key_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("answer_key_id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.Uuid(), nullable=False),
        sa.Column("accepted_options", sa.JSON(), nullable=False),
        sa.Column("is_cancelled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("scoring_instructions", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["answer_key_id"], ["official_answer_keys.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["previous_year_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("answer_key_id", "question_id", name="uq_ak_item_question"),
    )

    op.create_table(
        "question_explanations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.Uuid(), nullable=False),
        sa.Column("answer_key_id", sa.Uuid(), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("explanation_en", sa.Text(), nullable=True),
        sa.Column("explanation_ta", sa.Text(), nullable=True),
        sa.Column("structured_explanation", sa.JSON(), nullable=True),
        sa.Column("is_official_model_answer", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("contradicts_official_key", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("generation_method", sa.String(length=40), nullable=False, server_default="GEMINI_GROUNDED"),
        sa.Column("ai_model", sa.String(length=100), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("publication_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["answer_key_id"], ["official_answer_keys.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["question_id"], ["previous_year_questions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "question_explanation_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("explanation_id", sa.Uuid(), nullable=False),
        sa.Column("document_chunk_id", sa.Uuid(), nullable=True),
        sa.Column("source_document_id", sa.Uuid(), nullable=True),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["document_chunk_id"], ["document_chunks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["explanation_id"], ["question_explanations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_document_id"], ["source_documents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    # 4. Flashcards, Bookmarks, Notes, Highlights, Progress, Feedback & Bulk AI Jobs
    op.create_table(
        "flashcard_decks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("title_ta", sa.String(length=250), nullable=True),
        sa.Column("category", sa.String(length=60), nullable=False, server_default="DEFINITIONS"),
        sa.Column("exam_category_id", sa.Uuid(), nullable=True),
        sa.Column("subject_id", sa.Uuid(), nullable=True),
        sa.Column("topic_id", sa.Uuid(), nullable=True),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="both"),
        sa.Column("publication_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["exam_category_id"], ["exam_categories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "flashcards",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deck_id", sa.Uuid(), nullable=False),
        sa.Column("question_en", sa.Text(), nullable=False),
        sa.Column("question_ta", sa.Text(), nullable=True),
        sa.Column("answer_en", sa.Text(), nullable=False),
        sa.Column("answer_ta", sa.Text(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("difficulty", sa.String(length=32), nullable=False, server_default="STANDARD"),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["deck_id"], ["flashcard_decks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "flashcard_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("flashcard_id", sa.Uuid(), nullable=False),
        sa.Column("review_result", sa.String(length=32), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["flashcard_id"], ["flashcards.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "bookmarks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=False),
        sa.Column("title_snapshot", sa.String(length=300), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "resource_type", "resource_id", name="uq_student_bookmark"),
    )
    op.create_index("ix_bookmarks_student", "bookmarks", ["student_id"])

    op.create_table(
        "personal_notes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=True),
        sa.Column("resource_id", sa.String(length=120), nullable=True),
        sa.Column("topic_id", sa.Uuid(), nullable=True),
        sa.Column("collection_name", sa.String(length=120), nullable=False, server_default="General"),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("selected_excerpt", sa.Text(), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=True),
        sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_personal_notes_student", "personal_notes", ["student_id"])

    op.create_table(
        "student_highlights",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("study_material_version_id", sa.Uuid(), nullable=False),
        sa.Column("selected_text", sa.Text(), nullable=False),
        sa.Column("anchor_metadata", sa.JSON(), nullable=True),
        sa.Column("highlight_color", sa.String(length=24), nullable=False, server_default="yellow"),
        sa.Column("annotation", sa.Text(), nullable=True),
        sa.Column("anchor_valid", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["study_material_version_id"], ["study_material_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_student_highlights_student", "student_highlights", ["student_id"])

    op.create_table(
        "reading_progress",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=False),
        sa.Column("last_position", sa.JSON(), nullable=True),
        sa.Column("progress_status", sa.String(length=32), nullable=False, server_default="IN_PROGRESS"),
        sa.Column("active_reading_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_accessed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "resource_type", "resource_id", name="uq_student_progress"),
    )
    op.create_index("ix_reading_progress_student", "reading_progress", ["student_id"])

    op.create_table(
        "study_activity_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=False),
        sa.Column("activity_type", sa.String(length=48), nullable=False, server_default="READ"),
        sa.Column("active_duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "content_feedback",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=False),
        sa.Column("resource_version", sa.Integer(), nullable=True),
        sa.Column("feedback_category", sa.String(length=60), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("supporting_reference", sa.Text(), nullable=True),
        sa.Column("resolution_status", sa.String(length=32), nullable=False, server_default="OPEN"),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("resolution_history", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["resolved_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "content_generation_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("generation_type", sa.String(length=60), nullable=False),
        sa.Column("generation_configuration", sa.JSON(), nullable=False),
        sa.Column("total_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_duplicates", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="QUEUED"),
        sa.Column("token_usage", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost", sa.Float(), nullable=False, server_default="0"),
        sa.Column("results_summary", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    # Seed the 17 default learning material categories
    now = datetime.now(timezone.utc)
    cat_table = sa.table(
        "learning_content_categories",
        sa.column("id", sa.Uuid()),
        sa.column("code", sa.String()),
        sa.column("name_en", sa.String()),
        sa.column("name_ta", sa.String()),
        sa.column("is_system_default", sa.Boolean()),
        sa.column("is_active", sa.Boolean()),
        sa.column("display_order", sa.Integer()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        cat_table,
        [
            {
                "id": uuid.uuid4(),
                "code": ccode,
                "name_en": cen,
                "name_ta": cta,
                "is_system_default": True,
                "is_active": True,
                "display_order": order,
                "created_at": now,
                "updated_at": now,
            }
            for ccode, cen, cta, order in DEFAULT_LEARNING_CATEGORIES
        ],
    )


def downgrade() -> None:
    for tbl in [
        "content_generation_jobs",
        "content_feedback",
        "study_activity_logs",
        "reading_progress",
        "student_highlights",
        "personal_notes",
        "bookmarks",
        "flashcard_reviews",
        "flashcards",
        "flashcard_decks",
        "question_explanation_sources",
        "question_explanations",
        "official_answer_key_items",
        "official_answer_keys",
        "question_media",
        "previous_year_question_options",
        "previous_year_questions",
        "previous_year_papers",
        "study_material_sources",
        "study_material_exam_mappings",
        "study_material_versions",
        "study_materials",
        "learning_content_categories",
    ]:
        op.drop_table(tbl)

