"""Phase 3: TNPSC Examination Catalog, Hierarchical Syllabus, Document Ingestion & pgvector RAG.

Revision ID: 0003_phase3_syllabus_kb_rag
Revises: 0002_phase2_auth_rbac
Create Date: 2026-12-06

"""

from collections.abc import Sequence
from datetime import datetime, timezone
import uuid

from alembic import op
from pgvector.sqlalchemy import Vector
import sqlalchemy as sa

revision: str = "0003_phase3_syllabus_kb_rag"
down_revision: str | Sequence[str] | None = "0002_phase2_auth_rbac"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OFFICIAL_EXAM_CATEGORIES = [
    (
        "GROUP_1",
        "TNPSC Group I",
        "TNPSC குரூப் I",
        "Combined Civil Services Examination - I",
        "Combined Civil Services Examination - I (Group I Services) including Deputy Collector, DSP, Assistant Commissioner.",
        "https://www.tnpsc.gov.in/",
        "PUBLISHED",
    ),
    (
        "GROUP_2",
        "TNPSC Group II",
        "TNPSC குரூப் II",
        "Combined Civil Services Examination - II (Interview Posts)",
        "Combined Civil Services Examination - II (Interview Posts) such as Municipal Commissioner, Sub-Registrar, Probation Officer.",
        "https://www.tnpsc.gov.in/",
        "PUBLISHED",
    ),
    (
        "GROUP_2A",
        "TNPSC Group IIA",
        "TNPSC குரூப் IIA",
        "Combined Civil Services Examination - II (Non-Interview Posts)",
        "Combined Civil Services Examination - II (Non-Interview Posts) including Assistants and Personal Clerks in Secretariat/Departments.",
        "https://www.tnpsc.gov.in/",
        "PUBLISHED",
    ),
    (
        "GROUP_4",
        "TNPSC Group IV",
        "TNPSC குரூப் IV",
        "Combined Civil Services Examination - IV (Group IV & VAO)",
        "Ministerial, Typist, Steno-Typist, Junior Assistant, and Village Administrative Officer (VAO) posts.",
        "https://www.tnpsc.gov.in/",
        "PUBLISHED",
    ),
    (
        "CTSE",
        "Combined Technical Services Examination",
        "ஒருங்கிணைந்த தொழில்நுட்பப் பணிகள் தேர்வு",
        "Combined Technical Services Examination (CTSE)",
        "Diploma, Degree, and Interview/Non-Interview Technical posts notified by TNPSC.",
        "https://www.tnpsc.gov.in/",
        "PUBLISHED",
    ),
    (
        "GROUP_1B_1C",
        "TNPSC Group I-B & I-C Services",
        "TNPSC குரூப் I-B & I-C பணிகள்",
        "Group I-B and Group I-C Services",
        "Assistant Commissioner (HR&CE) and District Educational Officer examinations.",
        "https://www.tnpsc.gov.in/",
        "PUBLISHED",
    ),
    (
        "GROUP_7",
        "TNPSC Group VII Services",
        "TNPSC குரூப் VII பணிகள்",
        "Group VII-A & VII-B Services",
        "Executive Officer Grade-I and Grade-III (HR&CE) services.",
        "https://www.tnpsc.gov.in/",
        "PUBLISHED",
    ),
    (
        "GROUP_8",
        "TNPSC Group VIII Services",
        "TNPSC குரூப் VIII பணிகள்",
        "Group VIII Services",
        "Executive Officer Grade-IV (HR&CE) services.",
        "https://www.tnpsc.gov.in/",
        "PUBLISHED",
    ),
    (
        "DEPARTMENTAL",
        "TNPSC Departmental Examinations",
        "TNPSC துறைத் தேர்வுகள்",
        "Departmental Tests",
        "Departmental examinations conducted by TNPSC for Government of Tamil Nadu employees.",
        "https://www.tnpsc.gov.in/",
        "PUBLISHED",
    ),
]

OFFICIAL_SOURCES = [
    ("TNPSC Official Portal", "https://www.tnpsc.gov.in/", "www.tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TNPSC Official Syllabus", "https://www.tnpsc.gov.in/english/syllabus.html", "www.tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TNPSC Previous Year Question Papers", "https://tnpsc.gov.in/English/previous-questions.html", "tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TNPSC Answer Keys", "https://www.tnpsc.gov.in/English/answerkeys.aspx", "www.tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TNPSC Tamil Portal", "https://www.tnpsc.gov.in/tamil/Home.aspx", "www.tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TN School Education / Samacheer Kalvi", "https://tnschools.gov.in/", "tnschools.gov.in", "OFFICIAL_GOVERNMENT"),
    ("NCERT Textbooks Portal", "https://ncert.nic.in/textbook.php", "ncert.nic.in", "OFFICIAL_GOVERNMENT"),
    ("Press Information Bureau (PIB)", "https://pib.gov.in/", "pib.gov.in", "OFFICIAL_GOVERNMENT"),
    ("Reserve Bank of India (RBI)", "https://www.rbi.org.in/", "www.rbi.org.in", "OFFICIAL_GOVERNMENT"),
    ("ISRO Official Portal", "https://www.isro.gov.in/", "www.isro.gov.in", "OFFICIAL_GOVERNMENT"),
]

SUBJECT_CATALOG = [
    ("GEN_TAMIL", "General Tamil", "பொதுத் தமிழ்"),
    ("GEN_ENGLISH", "General English", "பொது ஆங்கிலம்"),
    ("GEN_STUDIES", "General Studies", "பொது அறிவு"),
    ("IND_HISTORY", "Indian History", "இந்திய வரலாறு"),
    ("TN_HISTORY", "History and Culture of Tamil Nadu", "தமிழக வரலாறு மற்றும் பண்பாடு"),
    ("INM", "Indian National Movement", "இந்திய தேசிய இயக்கம்"),
    ("IND_POLITY", "Indian Polity", "இந்திய ஆட்சியியல்"),
    ("IND_ECONOMY", "Indian Economy", "இந்தியப் பொருளாதாரம்"),
    ("GEOGRAPHY", "Geography", "புவியியல்"),
    ("GEN_SCIENCE", "General Science", "பொது அறிவியல்"),
    ("APTITUDE", "Aptitude and Mental Ability", "திறனறிவு மற்றும் மனக்கணக்கு நுண்ணறிவு"),
    ("TN_DEV_ADMIN", "Development Administration in Tamil Nadu", "தமிழக வளர்ச்சி நிர்வாகம்"),
    ("CURRENT_AFFAIRS", "Current Affairs", "நடப்பு நிகழ்வுகள்"),
]


def upgrade() -> None:
    bind = op.get_bind()
    now = datetime.now(timezone.utc)

    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # 1. exam_categories & exam_posts
    op.create_table(
        "exam_categories",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=50), nullable=False, unique=True),
        sa.Column("name_en", sa.String(length=200), nullable=False),
        sa.Column("name_ta", sa.String(length=200), nullable=False),
        sa.Column("classification", sa.String(length=120), nullable=False),
        sa.Column("description_en", sa.Text(), nullable=True),
        sa.Column("description_ta", sa.Text(), nullable=True),
        sa.Column("applicable_posts_summary", sa.Text(), nullable=True),
        sa.Column("eligibility_summary", sa.Text(), nullable=True),
        sa.Column("educational_qualification", sa.Text(), nullable=True),
        sa.Column("age_criteria", sa.Text(), nullable=True),
        sa.Column("official_source_url", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_exam_categories_code", "exam_categories", ["code"], unique=True)
    op.create_index("ix_exam_categories_status", "exam_categories", ["status"])

    op.create_table(
        "exam_posts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "exam_category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_categories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("post_name_en", sa.String(length=200), nullable=False),
        sa.Column("post_name_ta", sa.String(length=200), nullable=False),
        sa.Column("notification_reference", sa.String(length=120), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_exam_posts_exam_category_id", "exam_posts", ["exam_category_id"])

    # 2. subjects, units, topics, subtopics
    op.create_table(
        "subjects",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("subject_code", sa.String(length=60), nullable=False, unique=True),
        sa.Column("name_en", sa.String(length=200), nullable=False),
        sa.Column("name_ta", sa.String(length=200), nullable=False),
        sa.Column("description_en", sa.Text(), nullable=True),
        sa.Column("description_ta", sa.Text(), nullable=True),
        sa.Column("original_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("translation_status", sa.String(length=32), nullable=False, server_default="VERIFIED"),
        sa.Column("translation_source", sa.String(length=32), nullable=False, server_default="HUMAN"),
        sa.Column("translation_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_subjects_subject_code", "subjects", ["subject_code"], unique=True)

    op.create_table(
        "units",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "subject_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("subjects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("unit_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title_en", sa.String(length=250), nullable=False),
        sa.Column("title_ta", sa.String(length=250), nullable=False),
        sa.Column("description_en", sa.Text(), nullable=True),
        sa.Column("description_ta", sa.Text(), nullable=True),
        sa.Column("original_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("translation_status", sa.String(length=32), nullable=False, server_default="VERIFIED"),
        sa.Column("translation_source", sa.String(length=32), nullable=False, server_default="HUMAN"),
        sa.Column("translation_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_units_subject_id", "units", ["subject_id"])

    op.create_table(
        "topics",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "unit_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("units.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title_en", sa.String(length=300), nullable=False),
        sa.Column("title_ta", sa.String(length=300), nullable=False),
        sa.Column("description_en", sa.Text(), nullable=True),
        sa.Column("description_ta", sa.Text(), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("original_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("translation_status", sa.String(length=32), nullable=False, server_default="VERIFIED"),
        sa.Column("translation_source", sa.String(length=32), nullable=False, server_default="HUMAN"),
        sa.Column("translation_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_topics_unit_id", "topics", ["unit_id"])

    op.create_table(
        "subtopics",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "topic_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("topics.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title_en", sa.String(length=300), nullable=False),
        sa.Column("title_ta", sa.String(length=300), nullable=False),
        sa.Column("description_en", sa.Text(), nullable=True),
        sa.Column("description_ta", sa.Text(), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("original_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("translation_status", sa.String(length=32), nullable=False, server_default="VERIFIED"),
        sa.Column("translation_source", sa.String(length=32), nullable=False, server_default="HUMAN"),
        sa.Column("translation_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_subtopics_topic_id", "subtopics", ["topic_id"])

    # 3. knowledge_sources, source_sync_logs, source_documents
    op.create_table(
        "knowledge_sources",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("source_name", sa.String(length=200), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False, unique=True),
        sa.Column("allowed_domain", sa.String(length=255), nullable=False),
        sa.Column("source_authority", sa.String(length=40), nullable=False),
        sa.Column("synchronization_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("synchronization_schedule", sa.String(length=64), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_summary", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_knowledge_sources_allowed_domain", "knowledge_sources", ["allowed_domain"])

    op.create_table(
        "source_sync_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "source_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("discovered_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("downloaded_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_duplicate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_source_sync_logs_source_id", "source_sync_logs", ["source_id"])

    op.create_table(
        "source_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "source_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("knowledge_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "exam_category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_categories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "subject_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("subjects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("title_ta", sa.String(length=300), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("document_type", sa.String(length=64), nullable=False),
        sa.Column("original_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("source_authority", sa.String(length=40), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("notification_number", sa.String(length=100), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("examination_year", sa.Integer(), nullable=True),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "uploaded_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("processing_status", sa.String(length=32), nullable=False, server_default="UPLOADED"),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("publication_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("translation_status", sa.String(length=32), nullable=False, server_default="NOT_REQUIRED"),
        sa.Column("translation_source", sa.String(length=32), nullable=False, server_default="ORIGINAL"),
        sa.Column("ocr_avg_confidence", sa.Float(), nullable=True),
        sa.Column("ai_structured_data", sa.JSON(), nullable=True),
        sa.Column("ai_classification_uncertain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_source_documents_checksum", "source_documents", ["checksum"], unique=True)
    op.create_index("ix_source_documents_processing_status", "source_documents", ["processing_status"])
    op.create_index("ix_source_documents_publication_status", "source_documents", ["publication_status"])
    op.create_index("ix_source_documents_exam_category_id", "source_documents", ["exam_category_id"])

    # 4. exam_notifications, syllabus_versions, exam_stages, exam_papers, syllabus_content_mappings
    op.create_table(
        "exam_notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("notification_number", sa.String(length=100), nullable=False),
        sa.Column("notification_date", sa.Date(), nullable=True),
        sa.Column(
            "exam_category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_categories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("examination_year", sa.Integer(), nullable=False),
        sa.Column(
            "source_document_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("source_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_exam_notifications_exam_category_id", "exam_notifications", ["exam_category_id"])

    op.create_table(
        "syllabus_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "exam_category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_categories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "notification_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_notifications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("version_number", sa.String(length=40), nullable=False),
        sa.Column("title_en", sa.String(length=250), nullable=False),
        sa.Column("title_ta", sa.String(length=250), nullable=False),
        sa.Column("notification_reference", sa.String(length=120), nullable=True),
        sa.Column("official_publication_date", sa.Date(), nullable=True),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("applicable_year", sa.Integer(), nullable=True),
        sa.Column(
            "source_document_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("source_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column(
            "supersedes_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("verified_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("published_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("exam_category_id", "version_number", name="uq_syllabus_exam_version"),
    )
    op.create_index("ix_syllabus_versions_exam_category_id", "syllabus_versions", ["exam_category_id"])
    op.create_index("ix_syllabus_versions_status", "syllabus_versions", ["status"])

    op.create_table(
        "exam_stages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "syllabus_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("syllabus_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("stage_type", sa.String(length=50), nullable=False, server_default="PRELIMINARY"),
        sa.Column("name_en", sa.String(length=150), nullable=False),
        sa.Column("name_ta", sa.String(length=150), nullable=False),
        sa.Column("stage_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.create_index("ix_exam_stages_syllabus_version_id", "exam_stages", ["syllabus_version_id"])

    op.create_table(
        "exam_papers",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "exam_stage_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_stages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("paper_code", sa.String(length=50), nullable=False),
        sa.Column("paper_name_en", sa.String(length=200), nullable=False),
        sa.Column("paper_name_ta", sa.String(length=200), nullable=False),
        sa.Column("paper_type", sa.String(length=60), nullable=False, server_default="OBJECTIVE"),
        sa.Column("question_count", sa.Integer(), nullable=True),
        sa.Column("total_marks", sa.Integer(), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("qualifying_marks", sa.Integer(), nullable=True),
        sa.Column("category_qualifying_rules", sa.JSON(), nullable=True),
        sa.Column("negative_marking_rules", sa.JSON(), nullable=True),
        sa.Column("merit_ranking_rules", sa.Text(), nullable=True),
        sa.Column("is_eligibility_paper", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("evaluation_conditions", sa.JSON(), nullable=True),
        sa.Column("examination_standard", sa.String(length=120), nullable=True),
        sa.Column("examination_rules", sa.Text(), nullable=True),
        sa.Column("language_options", sa.JSON(), nullable=True),
        sa.Column("source_reference", sa.Text(), nullable=True),
    )
    op.create_index("ix_exam_papers_exam_stage_id", "exam_papers", ["exam_stage_id"])

    op.create_table(
        "syllabus_content_mappings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "syllabus_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("syllabus_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "exam_paper_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_papers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "subject_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("subjects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("unit_id", sa.Uuid(as_uuid=True), sa.ForeignKey("units.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("subtopic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subtopics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("indicative_question_count", sa.Integer(), nullable=True),
        sa.Column("is_mandatory_rule", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("coverage_notes_en", sa.Text(), nullable=True),
        sa.Column("coverage_notes_ta", sa.Text(), nullable=True),
        sa.Column("snapshot_title_en", sa.String(length=300), nullable=True),
        sa.Column("snapshot_title_ta", sa.String(length=300), nullable=True),
        sa.Column(
            "source_document_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("source_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_index("ix_syllabus_content_mappings_version_id", "syllabus_content_mappings", ["syllabus_version_id"])

    # 5. document_versions, document_pages, document_chunks, document_embeddings, jobs, review, logs
    op.create_table(
        "document_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("source_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("change_description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("document_id", "version_number", name="uq_doc_version_num"),
    )
    op.create_index("ix_document_versions_document_id", "document_versions", ["document_id"])

    op.create_table(
        "document_pages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "document_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("extraction_method", sa.String(length=32), nullable=False, server_default="PYMUPDF"),
        sa.Column("ocr_confidence", sa.Float(), nullable=True),
        sa.Column("low_confidence_flag", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("has_tables", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("has_images", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("extraction_status", sa.String(length=32), nullable=False, server_default="COMPLETED"),
        sa.UniqueConstraint("document_version_id", "page_number", name="uq_doc_page_num"),
    )
    op.create_index("ix_document_pages_document_version_id", "document_pages", ["document_version_id"])

    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "document_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("start_page", sa.Integer(), nullable=True),
        sa.Column("end_page", sa.Integer(), nullable=True),
        sa.Column("section_title", sa.String(length=300), nullable=True),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("token_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("content_checksum", sa.String(length=64), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("document_version_id", "chunk_index", name="uq_doc_chunk_idx"),
    )
    op.create_index("ix_document_chunks_document_version_id", "document_chunks", ["document_version_id"])
    op.create_index("ix_document_chunks_content_checksum", "document_chunks", ["content_checksum"])
    if bind.dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX ix_document_chunks_content_trgm ON document_chunks USING gin (content gin_trgm_ops)"
        )

    op.create_table(
        "document_embeddings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "chunk_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("document_chunks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "embedding",
            Vector(768) if bind.dialect.name == "postgresql" else sa.JSON(),
            nullable=False,
        ),
        sa.Column("embedding_provider", sa.String(length=32), nullable=False, server_default="google-gemini"),
        sa.Column("embedding_model", sa.String(length=80), nullable=False),
        sa.Column("embedding_dimensions", sa.Integer(), nullable=False, server_default="768"),
        sa.Column("content_checksum", sa.String(length=64), nullable=False),
        sa.Column("index_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_document_embeddings_chunk_id", "document_embeddings", ["chunk_id"])
    op.create_index("ix_document_embeddings_is_active", "document_embeddings", ["is_active"])
    if bind.dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX ix_document_embeddings_hnsw ON document_embeddings USING hnsw (embedding vector_cosine_ops)"
        )

    op.create_table(
        "document_topic_mappings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("source_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("subject_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("unit_id", sa.Uuid(as_uuid=True), sa.ForeignKey("units.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("subtopic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subtopics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("classification_method", sa.String(length=32), nullable=False, server_default="MANUAL"),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
    )
    op.create_index("ix_document_topic_mappings_document_id", "document_topic_mappings", ["document_id"])

    op.create_table(
        "ingestion_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "document_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("job_type", sa.String(length=40), nullable=False, server_default="FULL_INGESTION"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="QUEUED"),
        sa.Column("progress_percentage", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_step", sa.String(length=64), nullable=False, server_default="QUEUED"),
        sa.Column("total_pages", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processed_pages", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("generated_chunks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("generated_embeddings", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ingestion_jobs_document_version_id", "ingestion_jobs", ["document_version_id"])
    op.create_index("ix_ingestion_jobs_status", "ingestion_jobs", ["status"])

    op.create_table(
        "content_review_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_content_review_history_resource", "content_review_history", ["resource_type", "resource_id"])

    op.create_table(
        "knowledge_search_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("search_query", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("search_filters", sa.JSON(), nullable=True),
        sa.Column("result_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("response_time_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("is_admin_test", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "ai_usage_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("operation_type", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=80), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("request_status", sa.String(length=32), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("estimated_cost", sa.Float(), nullable=False, server_default="0"),
        sa.Column("content_checksum", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_usage_logs_operation_type", "ai_usage_logs", ["operation_type"])

    op.create_table(
        "rag_eval_cases",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("expected_document_id", sa.Uuid(as_uuid=True), sa.ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("expected_topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("expected_keywords", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # Seed official TNPSC exam categories, VAO post under Group IV, sources, and subjects
    cat_table = sa.table(
        "exam_categories",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("code", sa.String),
        sa.column("name_en", sa.String),
        sa.column("name_ta", sa.String),
        sa.column("classification", sa.String),
        sa.column("description_en", sa.Text),
        sa.column("official_source_url", sa.Text),
        sa.column("status", sa.String),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    cat_ids: dict[str, uuid.UUID] = {}
    cat_rows = []
    for code, name_en, name_ta, cls_name, desc_en, src_url, st in OFFICIAL_EXAM_CATEGORIES:
        cid = uuid.uuid4()
        cat_ids[code] = cid
        cat_rows.append(
            {
                "id": cid,
                "code": code,
                "name_en": name_en,
                "name_ta": name_ta,
                "classification": cls_name,
                "description_en": desc_en,
                "official_source_url": src_url,
                "status": st,
                "created_at": now,
                "updated_at": now,
            }
        )
    op.bulk_insert(cat_table, cat_rows)

    posts_table = sa.table(
        "exam_posts",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("exam_category_id", sa.Uuid(as_uuid=True)),
        sa.column("post_name_en", sa.String),
        sa.column("post_name_ta", sa.String),
        sa.column("description", sa.Text),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        posts_table,
        [
            {
                "id": uuid.uuid4(),
                "exam_category_id": cat_ids["GROUP_4"],
                "post_name_en": "Village Administrative Officer (VAO)",
                "post_name_ta": "கிராம நிர்வாக அலுவலர் (VAO)",
                "description": "Official post classified under Combined Civil Services Examination - IV (Group IV).",
                "created_at": now,
            },
            {
                "id": uuid.uuid4(),
                "exam_category_id": cat_ids["GROUP_4"],
                "post_name_en": "Junior Assistant (Non-Security)",
                "post_name_ta": "இளநிலை உதவியாளர்",
                "description": "Tamil Nadu Ministerial / Judicial Ministerial Service post under Group IV.",
                "created_at": now,
            },
        ],
    )

    sources_table = sa.table(
        "knowledge_sources",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("source_name", sa.String),
        sa.column("source_url", sa.Text),
        sa.column("allowed_domain", sa.String),
        sa.column("source_authority", sa.String),
        sa.column("synchronization_enabled", sa.Boolean),
        sa.column("status", sa.String),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        sources_table,
        [
            {
                "id": uuid.uuid4(),
                "source_name": sname,
                "source_url": surl,
                "allowed_domain": dom,
                "source_authority": auth,
                "synchronization_enabled": True,
                "status": "ACTIVE",
                "created_at": now,
                "updated_at": now,
            }
            for sname, surl, dom, auth in OFFICIAL_SOURCES
        ],
    )

    subjects_table = sa.table(
        "subjects",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("subject_code", sa.String),
        sa.column("name_en", sa.String),
        sa.column("name_ta", sa.String),
        sa.column("original_language", sa.String),
        sa.column("translation_status", sa.String),
        sa.column("translation_source", sa.String),
        sa.column("translation_verified", sa.Boolean),
        sa.column("status", sa.String),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        subjects_table,
        [
            {
                "id": uuid.uuid4(),
                "subject_code": scode,
                "name_en": sen,
                "name_ta": sta,
                "original_language": "en",
                "translation_status": "VERIFIED",
                "translation_source": "HUMAN",
                "translation_verified": True,
                "status": "ACTIVE",
                "created_at": now,
                "updated_at": now,
            }
            for scode, sen, sta in SUBJECT_CATALOG
        ],
    )


def downgrade() -> None:
    op.drop_table("rag_eval_cases")
    op.drop_index("ix_ai_usage_logs_operation_type", table_name="ai_usage_logs")
    op.drop_table("ai_usage_logs")
    op.drop_table("knowledge_search_logs")
    op.drop_index("ix_content_review_history_resource", table_name="content_review_history")
    op.drop_table("content_review_history")
    op.drop_index("ix_ingestion_jobs_status", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_document_version_id", table_name="ingestion_jobs")
    op.drop_table("ingestion_jobs")
    op.drop_index("ix_document_topic_mappings_document_id", table_name="document_topic_mappings")
    op.drop_table("document_topic_mappings")
    op.drop_index("ix_document_embeddings_is_active", table_name="document_embeddings")
    op.drop_index("ix_document_embeddings_chunk_id", table_name="document_embeddings")
    op.drop_table("document_embeddings")
    op.drop_index("ix_document_chunks_content_checksum", table_name="document_chunks")
    op.drop_index("ix_document_chunks_document_version_id", table_name="document_chunks")
    op.drop_table("document_chunks")
    op.drop_index("ix_document_pages_document_version_id", table_name="document_pages")
    op.drop_table("document_pages")
    op.drop_index("ix_document_versions_document_id", table_name="document_versions")
    op.drop_table("document_versions")
    op.drop_index("ix_syllabus_content_mappings_version_id", table_name="syllabus_content_mappings")
    op.drop_table("syllabus_content_mappings")
    op.drop_index("ix_exam_papers_exam_stage_id", table_name="exam_papers")
    op.drop_table("exam_papers")
    op.drop_index("ix_exam_stages_syllabus_version_id", table_name="exam_stages")
    op.drop_table("exam_stages")
    op.drop_index("ix_syllabus_versions_status", table_name="syllabus_versions")
    op.drop_index("ix_syllabus_versions_exam_category_id", table_name="syllabus_versions")
    op.drop_table("syllabus_versions")
    op.drop_index("ix_exam_notifications_exam_category_id", table_name="exam_notifications")
    op.drop_table("exam_notifications")
    op.drop_index("ix_source_documents_exam_category_id", table_name="source_documents")
    op.drop_index("ix_source_documents_publication_status", table_name="source_documents")
    op.drop_index("ix_source_documents_processing_status", table_name="source_documents")
    op.drop_index("ix_source_documents_checksum", table_name="source_documents")
    op.drop_table("source_documents")
    op.drop_index("ix_source_sync_logs_source_id", table_name="source_sync_logs")
    op.drop_table("source_sync_logs")
    op.drop_index("ix_knowledge_sources_allowed_domain", table_name="knowledge_sources")
    op.drop_table("knowledge_sources")
    op.drop_index("ix_subtopics_topic_id", table_name="subtopics")
    op.drop_table("subtopics")
    op.drop_index("ix_topics_unit_id", table_name="topics")
    op.drop_table("topics")
    op.drop_index("ix_units_subject_id", table_name="units")
    op.drop_table("units")
    op.drop_index("ix_subjects_subject_code", table_name="subjects")
    op.drop_table("subjects")
    op.drop_index("ix_exam_posts_exam_category_id", table_name="exam_posts")
    op.drop_table("exam_posts")
    op.drop_index("ix_exam_categories_status", table_name="exam_categories")
    op.drop_index("ix_exam_categories_code", table_name="exam_categories")
    op.drop_table("exam_categories")
