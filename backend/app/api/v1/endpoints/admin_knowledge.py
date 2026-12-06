"""Admin Knowledge Base Dashboard, Document Library, Review, Sources, Jobs, and RAG Playground."""

import csv
from datetime import date, datetime, timedelta, timezone
import io
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permissions
from app.core.exceptions import ConflictError, NotFoundError
from app.db.session import get_db
from app.models.knowledge import (
    AIUsageLog,
    ContentReviewHistory,
    ContentReviewStatus,
    DocumentChunk,
    DocumentEmbedding,
    DocumentPage,
    DocumentVersion,
    IngestionJob,
    KnowledgeSource,
    ProcessingStatus,
    RagEvalCase,
    SourceAuthority,
    SourceDocument,
    SourceSyncLog,
)
from app.models.rbac import PermissionKey
from app.models.syllabus import ExamCategory, Subject, SyllabusVersion, Topic
from app.schemas.common import ApiResponse, PaginatedData
from app.schemas.knowledge import (
    DocumentChunkRead,
    DocumentPageRead,
    DocumentReviewRequest,
    ImportUrlRequest,
    IngestionJobRead,
    KnowledgeSearchRequest,
    KnowledgeSourceCreate,
    KnowledgeSourceRead,
    KnowledgeSourceUpdate,
    RagEvalCaseCreate,
    SourceDocumentRead,
    SourceDocumentUpdate,
)
from app.services.ai_service import AIService
from app.services.ingestion_pipeline_service import IngestionPipelineService
from app.services.rag_retrieval_service import RAGRetrievalService
from app.services.source_discovery_service import SourceDiscoveryService
from app.services.storage_service import StorageService
from app.services.url_security import validate_safe_external_url
from app.workers.celery_app import ingest_document_task

router = APIRouter(prefix="/admin/knowledge", tags=["Admin Knowledge Base"])


def _enqueue_ingestion_or_inline(job_id: uuid.UUID) -> bool:
    """Attempt Celery dispatch; returns True if queued on broker."""
    try:
        ingest_document_task.delay(str(job_id))
        return True
    except Exception:
        return False


# --- Knowledge Base Dashboard (13 Real DB KPIs + 8 Analytics Series) ---
@router.get("/dashboard", response_model=ApiResponse[dict])
async def get_knowledge_dashboard(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    docs = list((await session.execute(select(SourceDocument))).scalars().all())
    exams = {
        e.id: e.name_en for e in (await session.execute(select(ExamCategory))).scalars().all()
    }
    ai_logs = list((await session.execute(select(AIUsageLog))).scalars().all())
    total_syllabus_versions = int(
        (await session.execute(select(func.count(SyllabusVersion.id)))).scalar_one()
    )
    total_subjects = int((await session.execute(select(func.count(Subject.id)))).scalar_one())
    total_topics = int((await session.execute(select(func.count(Topic.id)))).scalar_one())
    total_chunks = int((await session.execute(select(func.count(DocumentChunk.id)))).scalar_one())
    active_embeddings = int(
        (
            await session.execute(
                select(func.count(DocumentEmbedding.id)).where(
                    DocumentEmbedding.is_active.is_(True)
                )
            )
        ).scalar_one()
    )

    by_exam: dict[str, int] = {}
    by_category: dict[str, int] = {}
    by_lang: dict[str, int] = {}
    by_proc: dict[str, int] = {}
    by_verif: dict[str, int] = {}

    official_count = 0
    published_count = 0
    pending_review_count = 0
    processing_count = 0
    failed_count = 0

    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    ingestion_trends: dict[str, int] = {
        (today_start - timedelta(days=i)).strftime("%b %d"): 0 for i in range(6, -1, -1)
    }

    for d in docs:
        if d.source_authority == SourceAuthority.OFFICIAL_TNPSC.value:
            official_count += 1
        if d.publication_status == ContentReviewStatus.PUBLISHED.value:
            published_count += 1
        if d.verification_status == ContentReviewStatus.PENDING_REVIEW.value:
            pending_review_count += 1
        if d.processing_status in (
            ProcessingStatus.QUEUED.value,
            ProcessingStatus.EXTRACTING_TEXT.value,
            ProcessingStatus.OCR_PROCESSING.value,
            ProcessingStatus.CLASSIFYING.value,
            ProcessingStatus.STRUCTURING.value,
            ProcessingStatus.CHUNKING.value,
            ProcessingStatus.GENERATING_EMBEDDINGS.value,
        ):
            processing_count += 1
        if d.processing_status == ProcessingStatus.FAILED.value:
            failed_count += 1

        ex_name = exams.get(d.exam_category_id, "Unmapped") if d.exam_category_id else "Unmapped"
        by_exam[ex_name] = by_exam.get(ex_name, 0) + 1
        by_category[d.document_type] = by_category.get(d.document_type, 0) + 1
        by_lang[d.original_language] = by_lang.get(d.original_language, 0) + 1
        by_proc[d.processing_status] = by_proc.get(d.processing_status, 0) + 1
        by_verif[d.verification_status] = by_verif.get(d.verification_status, 0) + 1

        day_key = d.created_at.strftime("%b %d")
        if day_key in ingestion_trends:
            ingestion_trends[day_key] += 1

    ai_trends: dict[str, int] = {k: 0 for k in ingestion_trends}
    emb_trends: dict[str, int] = {k: 0 for k in ingestion_trends}
    gemini_tokens = 0
    for log in ai_logs:
        gemini_tokens += log.input_tokens + log.output_tokens
        day_key = log.created_at.strftime("%b %d")
        if day_key in ai_trends:
            ai_trends[day_key] += 1
            if "EMBEDDING" in log.operation_type:
                emb_trends[day_key] += 1

    gemini_health = AIService(session).validate_model_availability()

    return ApiResponse(
        data={
            "kpis": {
                "total_source_documents": len(docs),
                "official_tnpsc_documents": official_count,
                "published_documents": published_count,
                "pending_review_documents": pending_review_count,
                "processing_documents": processing_count,
                "failed_documents": failed_count,
                "total_syllabus_versions": total_syllabus_versions,
                "total_subjects": total_subjects,
                "total_topics": total_topics,
                "total_knowledge_chunks": total_chunks,
                "active_vector_embeddings": active_embeddings,
                "gemini_requests": len(ai_logs),
                "gemini_token_usage": gemini_tokens,
            },
            "gemini_status": gemini_health,
            "charts": {
                "documents_by_examination": [{"name": k, "value": v} for k, v in by_exam.items()],
                "documents_by_category": [{"name": k, "value": v} for k, v in by_category.items()],
                "documents_by_language": [{"name": k, "value": v} for k, v in by_lang.items()],
                "processing_status_distribution": [{"name": k, "value": v} for k, v in by_proc.items()],
                "content_verification_distribution": [{"name": k, "value": v} for k, v in by_verif.items()],
                "document_ingestion_trends": [{"label": k, "count": v} for k, v in ingestion_trends.items()],
                "ai_request_trends": [{"label": k, "count": v} for k, v in ai_trends.items()],
                "embedding_generation_trends": [{"label": k, "count": v} for k, v in emb_trends.items()],
            },
        }
    )


# --- Document Library & Upload ---
@router.get("/documents", response_model=ApiResponse[PaginatedData[SourceDocumentRead]])
async def admin_list_documents(
    search: str | None = Query(default=None),
    document_type: str | None = Query(default=None),
    exam_category_id: uuid.UUID | None = Query(default=None),
    language: str | None = Query(default=None),
    processing_status: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    publication_status: str | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[SourceDocumentRead]]:
    stmt = select(SourceDocument)
    count_stmt = select(func.count(SourceDocument.id))
    filters = []
    if search:
        pat = f"%{search.strip()}%"
        filters.append(
            or_(
                SourceDocument.title.ilike(pat),
                SourceDocument.notification_number.ilike(pat),
                SourceDocument.checksum.ilike(pat),
            )
        )
    if document_type:
        filters.append(SourceDocument.document_type == document_type)
    if exam_category_id:
        filters.append(SourceDocument.exam_category_id == exam_category_id)
    if language:
        filters.append(SourceDocument.original_language == language)
    if processing_status:
        filters.append(SourceDocument.processing_status == processing_status)
    if verification_status:
        filters.append(SourceDocument.verification_status == verification_status)
    if publication_status:
        filters.append(SourceDocument.publication_status == publication_status)

    for cond in filters:
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    sort_col = {
        "created_at": SourceDocument.created_at,
        "title": SourceDocument.title,
        "file_size": SourceDocument.file_size,
        "examination_year": SourceDocument.examination_year,
    }.get(sort_by, SourceDocument.created_at)
    stmt = stmt.order_by(sort_col.asc() if sort_dir == "asc" else sort_col.desc()).limit(limit).offset(offset)

    items = list((await session.execute(stmt)).scalars().all())
    total = int((await session.execute(count_stmt)).scalar_one())
    return ApiResponse(
        data=PaginatedData(
            items=[SourceDocumentRead.model_validate(i) for i in items],
            total=total,
            limit=limit,
            offset=offset,
        )
    )


@router.get("/documents/export")
async def admin_export_documents_csv(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> Response:
    docs = list(
        (await session.execute(select(SourceDocument).order_by(SourceDocument.created_at.desc())))
        .scalars()
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "ID",
            "Title",
            "Category",
            "Language",
            "Authority",
            "Year",
            "Processing Status",
            "Verification Status",
            "Publication Status",
            "SHA-256",
            "Uploaded At",
        ]
    )
    for d in docs:
        writer.writerow(
            [
                str(d.id),
                d.title,
                d.document_type,
                d.original_language,
                d.source_authority,
                d.examination_year or "",
                d.processing_status,
                d.verification_status,
                d.publication_status,
                d.checksum,
                d.created_at.isoformat(),
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="tnpsc_knowledge_documents.csv"'},
    )


@router.post("/documents/upload", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
async def admin_upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    document_type: str = Form("OFFICIAL_SYLLABUS"),
    source_authority: str = Form("OFFICIAL_TNPSC"),
    original_language: str = Form("en"),
    exam_category_id: uuid.UUID | None = Form(None),
    subject_id: uuid.UUID | None = Form(None),
    examination_year: int | None = Form(None),
    notification_number: str | None = Form(None),
    source_url: str | None = Form(None),
    publication_date: date | None = Form(None),
    description: str | None = Form(None),
    process_immediately: bool = Form(True),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    content = await file.read()
    pipeline = IngestionPipelineService(session)
    doc, version, job = await pipeline.register_uploaded_document(
        filename=file.filename or "upload.pdf",
        content=content,
        title=title,
        document_type=document_type,
        source_authority=source_authority,
        exam_category_id=exam_category_id,
        subject_id=subject_id,
        original_language=original_language,
        source_url=source_url,
        notification_number=notification_number,
        publication_date=publication_date,
        examination_year=examination_year,
        description=description,
        uploaded_by=ctx.user.id,
    )
    if process_immediately:
        # Execute synchronously if caller requested immediate verification, or queue on Celery
        queued = _enqueue_ingestion_or_inline(job.id)
        if not queued:
            job = await pipeline.process_document_version(job_id=job.id)
            await session.refresh(doc)

    return ApiResponse(
        data={
            "document": SourceDocumentRead.model_validate(doc).model_dump(mode="json"),
            "version_id": str(version.id),
            "job": IngestionJobRead.model_validate(job).model_dump(mode="json"),
        },
        message="Document uploaded and queued for ingestion.",
    )


@router.post("/documents/import-url", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
async def admin_import_from_url(
    payload: ImportUrlRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    doc, job_id = await SourceDiscoveryService(session).import_from_approved_url(
        url=payload.url,
        title=payload.title,
        document_type=payload.document_type,
        exam_category_id=payload.exam_category_id,
        subject_id=payload.subject_id,
        examination_year=payload.examination_year,
        notification_number=payload.notification_number,
        actor_id=ctx.user.id,
    )
    if payload.process_immediately and not _enqueue_ingestion_or_inline(job_id):
        await IngestionPipelineService(session).process_document_version(job_id=job_id)
        await session.refresh(doc)
    return ApiResponse(
        data={"document": SourceDocumentRead.model_validate(doc).model_dump(mode="json"), "job_id": str(job_id)},
        message="Official document imported and queued.",
    )


@router.get("/documents/{document_id}", response_model=ApiResponse[dict])
async def admin_get_document_detail(
    document_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    doc = (
        await session.execute(select(SourceDocument).where(SourceDocument.id == document_id))
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Document not found.")

    latest_ver = (
        await session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == doc.id)
            .order_by(DocumentVersion.version_number.desc())
        )
    ).scalars().first()

    latest_job = None
    if latest_ver:
        latest_job = (
            await session.execute(
                select(IngestionJob)
                .where(IngestionJob.document_version_id == latest_ver.id)
                .order_by(IngestionJob.created_at.desc())
            )
        ).scalars().first()

    reviews = list(
        (
            await session.execute(
                select(ContentReviewHistory)
                .where(
                    ContentReviewHistory.resource_type == "source_document",
                    ContentReviewHistory.resource_id == str(doc.id),
                )
                .order_by(ContentReviewHistory.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    return ApiResponse(
        data={
            "document": SourceDocumentRead.model_validate(doc).model_dump(mode="json"),
            "latest_version_number": latest_ver.version_number if latest_ver else 1,
            "latest_job": IngestionJobRead.model_validate(latest_job).model_dump(mode="json")
            if latest_job
            else None,
            "review_history": [
                {
                    "id": str(r.id),
                    "previous_status": r.previous_status,
                    "new_status": r.new_status,
                    "review_notes": r.review_notes,
                    "created_at": r.created_at.isoformat(),
                }
                for r in reviews
            ],
        }
    )


@router.get("/documents/{document_id}/preview")
async def admin_preview_document(
    document_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> Response:
    doc = (
        await session.execute(select(SourceDocument).where(SourceDocument.id == document_id))
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Document not found.")
    stored = StorageService().read_knowledge_document(doc.storage_path)
    if stored is None:
        raise NotFoundError("Stored document bytes not found.")
    data, _ = stored
    return Response(
        content=data,
        media_type=doc.mime_type,
        headers={"Content-Disposition": f'inline; filename="{doc.title[:80]}"'},
    )


@router.get("/documents/{document_id}/pages", response_model=ApiResponse[list[DocumentPageRead]])
async def admin_get_document_pages(
    document_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[DocumentPageRead]]:
    latest_ver = (
        await session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == document_id)
            .order_by(DocumentVersion.version_number.desc())
        )
    ).scalars().first()
    if latest_ver is None:
        return ApiResponse(data=[])
    pages = list(
        (
            await session.execute(
                select(DocumentPage)
                .where(DocumentPage.document_version_id == latest_ver.id)
                .order_by(DocumentPage.page_number.asc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[DocumentPageRead.model_validate(p) for p in pages])


@router.get("/documents/{document_id}/chunks", response_model=ApiResponse[list[DocumentChunkRead]])
async def admin_get_document_chunks(
    document_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[DocumentChunkRead]]:
    latest_ver = (
        await session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == document_id)
            .order_by(DocumentVersion.version_number.desc())
        )
    ).scalars().first()
    if latest_ver is None:
        return ApiResponse(data=[])
    chunks = list(
        (
            await session.execute(
                select(DocumentChunk)
                .where(DocumentChunk.document_version_id == latest_ver.id)
                .order_by(DocumentChunk.chunk_index.asc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[DocumentChunkRead.model_validate(c) for c in chunks])


@router.patch("/documents/{document_id}", response_model=ApiResponse[SourceDocumentRead])
async def admin_update_document(
    document_id: uuid.UUID,
    payload: SourceDocumentUpdate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SourceDocumentRead]:
    doc = (
        await session.execute(select(SourceDocument).where(SourceDocument.id == document_id))
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Document not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(doc, field, val)
    await session.commit()
    await session.refresh(doc)
    return ApiResponse(data=SourceDocumentRead.model_validate(doc))


@router.post("/documents/{document_id}/process", response_model=ApiResponse[IngestionJobRead])
async def admin_process_document(
    document_id: uuid.UUID,
    inline: bool = Query(default=True),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[IngestionJobRead]:
    latest_ver = (
        await session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == document_id)
            .order_by(DocumentVersion.version_number.desc())
        )
    ).scalars().first()
    if latest_ver is None:
        raise NotFoundError("Document version not found.")

    job = IngestionJob(
        document_version_id=latest_ver.id,
        job_type="REPROCESS",
        status=ProcessingStatus.QUEUED.value,
        progress_percentage=5,
        current_step="QUEUED",
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)

    if inline or not _enqueue_ingestion_or_inline(job.id):
        job = await IngestionPipelineService(session).process_document_version(job_id=job.id)
    return ApiResponse(data=IngestionJobRead.model_validate(job))


@router.post("/documents/{document_id}/approve", response_model=ApiResponse[SourceDocumentRead])
async def admin_approve_document(
    document_id: uuid.UUID,
    payload: DocumentReviewRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.REVIEW_AI_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SourceDocumentRead]:
    doc = await IngestionPipelineService(session).review_document(
        document_id=document_id,
        actor_id=ctx.user.id,
        decision="APPROVE",
        notes=payload.notes if payload else None,
    )
    return ApiResponse(data=SourceDocumentRead.model_validate(doc))


@router.post("/documents/{document_id}/reject", response_model=ApiResponse[SourceDocumentRead])
async def admin_reject_document(
    document_id: uuid.UUID,
    payload: DocumentReviewRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.REVIEW_AI_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SourceDocumentRead]:
    doc = await IngestionPipelineService(session).review_document(
        document_id=document_id,
        actor_id=ctx.user.id,
        decision="REJECT",
        notes=payload.notes if payload else None,
    )
    return ApiResponse(data=SourceDocumentRead.model_validate(doc))


@router.post("/documents/{document_id}/publish", response_model=ApiResponse[SourceDocumentRead])
async def admin_publish_document(
    document_id: uuid.UUID,
    payload: DocumentReviewRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SourceDocumentRead]:
    """Only administrators with publishing permission (MANAGE_EXAMS) may publish content."""
    doc = await IngestionPipelineService(session).review_document(
        document_id=document_id,
        actor_id=ctx.user.id,
        decision="PUBLISH",
        notes=payload.notes if payload else None,
    )
    return ApiResponse(data=SourceDocumentRead.model_validate(doc))


@router.post("/documents/{document_id}/archive", response_model=ApiResponse[SourceDocumentRead])
async def admin_archive_document(
    document_id: uuid.UUID,
    payload: DocumentReviewRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SourceDocumentRead]:
    doc = await IngestionPipelineService(session).review_document(
        document_id=document_id,
        actor_id=ctx.user.id,
        decision="ARCHIVE",
        notes=payload.notes if payload else None,
    )
    return ApiResponse(data=SourceDocumentRead.model_validate(doc))


@router.post("/documents/{document_id}/reindex", response_model=ApiResponse[IngestionJobRead])
async def admin_reindex_document(
    document_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[IngestionJobRead]:
    job = await IngestionPipelineService(session).reindex_document(
        document_id=document_id, actor_id=ctx.user.id
    )
    return ApiResponse(data=IngestionJobRead.model_validate(job))


# --- Admin Search Playground & RAG Evaluation ---
@router.post("/search", response_model=ApiResponse[dict])
async def admin_playground_search(
    payload: KnowledgeSearchRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    """Admin-only retrieval playground supporting draft inspection and optional grounded answer."""
    result = await RAGRetrievalService(session).search(
        query=payload.query,
        user_id=ctx.user.id,
        language=payload.language,
        exam_category_id=payload.exam_category_id,
        subject_id=payload.subject_id,
        document_type=payload.document_type,
        examination_year=payload.examination_year,
        source_authority=payload.source_authority,
        top_k=payload.top_k,
        mode=payload.mode,
        allow_unpublished=payload.include_unpublished,
        generate_grounded_answer=payload.generate_grounded_answer,
    )
    return ApiResponse(data=result)


@router.post("/eval/cases", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
async def admin_create_eval_case(
    payload: RagEvalCaseCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    case = RagEvalCase(
        question=payload.question.strip(),
        language=payload.language,
        expected_document_id=payload.expected_document_id,
        expected_topic_id=payload.expected_topic_id,
        expected_keywords=payload.expected_keywords,
    )
    session.add(case)
    await session.commit()
    await session.refresh(case)
    return ApiResponse(data={"id": str(case.id), "question": case.question, "language": case.language})


@router.get("/eval", response_model=ApiResponse[dict])
async def admin_run_rag_evaluation(
    k: int = Query(default=5, ge=1, le=20),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    report = await RAGRetrievalService(session).evaluate_retrieval(k=k)
    return ApiResponse(data=report)


# --- Knowledge Sources & Sync ---
@router.get("/sources", response_model=ApiResponse[list[KnowledgeSourceRead]])
async def admin_list_sources(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[KnowledgeSourceRead]]:
    items = list(
        (await session.execute(select(KnowledgeSource).order_by(KnowledgeSource.source_name.asc())))
        .scalars()
        .all()
    )
    return ApiResponse(data=[KnowledgeSourceRead.model_validate(s) for s in items])


@router.post("/sources", response_model=ApiResponse[KnowledgeSourceRead], status_code=status.HTTP_201_CREATED)
async def admin_create_source(
    payload: KnowledgeSourceCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[KnowledgeSourceRead]:
    safe_url = validate_safe_external_url(
        payload.source_url, allowed_domains={payload.allowed_domain}, resolve_dns=False
    )
    existing = (
        await session.execute(select(KnowledgeSource).where(KnowledgeSource.source_url == safe_url))
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("A knowledge source with this URL already exists.")

    src = KnowledgeSource(
        source_name=payload.source_name.strip(),
        source_url=safe_url,
        allowed_domain=payload.allowed_domain.strip().lower(),
        source_authority=payload.source_authority,
        synchronization_enabled=payload.synchronization_enabled,
        synchronization_schedule=payload.synchronization_schedule,
    )
    session.add(src)
    await session.commit()
    await session.refresh(src)
    return ApiResponse(data=KnowledgeSourceRead.model_validate(src))


@router.patch("/sources/{source_id}", response_model=ApiResponse[KnowledgeSourceRead])
async def admin_update_source(
    source_id: uuid.UUID,
    payload: KnowledgeSourceUpdate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[KnowledgeSourceRead]:
    src = (
        await session.execute(select(KnowledgeSource).where(KnowledgeSource.id == source_id))
    ).scalar_one_or_none()
    if src is None:
        raise NotFoundError("Knowledge source not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(src, field, val)
    await session.commit()
    await session.refresh(src)
    return ApiResponse(data=KnowledgeSourceRead.model_validate(src))


@router.post("/sources/{source_id}/sync", response_model=ApiResponse[dict])
async def admin_sync_source(
    source_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    log: SourceSyncLog = await SourceDiscoveryService(session).sync_source(
        source_id=source_id, actor_id=ctx.user.id
    )
    return ApiResponse(
        data={
            "id": str(log.id),
            "status": log.status,
            "discovered_count": log.discovered_count,
            "downloaded_count": log.downloaded_count,
            "skipped_duplicate_count": log.skipped_duplicate_count,
            "failed_count": log.failed_count,
            "details": log.details,
        }
    )


# --- Ingestion Jobs ---
@router.get("/jobs", response_model=ApiResponse[list[IngestionJobRead]])
async def admin_list_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[IngestionJobRead]]:
    stmt = select(IngestionJob)
    if status_filter:
        stmt = stmt.where(IngestionJob.status == status_filter)
    stmt = stmt.order_by(IngestionJob.created_at.desc()).limit(limit)
    jobs = list((await session.execute(stmt)).scalars().all())
    return ApiResponse(data=[IngestionJobRead.model_validate(j) for j in jobs])


@router.get("/jobs/{job_id}", response_model=ApiResponse[IngestionJobRead])
async def admin_get_job(
    job_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[IngestionJobRead]:
    job = (await session.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
    if job is None:
        raise NotFoundError("Ingestion job not found.")
    return ApiResponse(data=IngestionJobRead.model_validate(job))


@router.post("/jobs/{job_id}/retry", response_model=ApiResponse[IngestionJobRead])
async def admin_retry_job(
    job_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[IngestionJobRead]:
    job = (await session.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
    if job is None:
        raise NotFoundError("Ingestion job not found.")
    job.retry_count += 1
    job.cancel_requested = False
    job.status = ProcessingStatus.QUEUED.value
    await session.commit()
    job = await IngestionPipelineService(session).process_document_version(job_id=job.id)
    return ApiResponse(data=IngestionJobRead.model_validate(job))


@router.post("/jobs/{job_id}/cancel", response_model=ApiResponse[IngestionJobRead])
async def admin_cancel_job(
    job_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[IngestionJobRead]:
    job = (await session.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
    if job is None:
        raise NotFoundError("Ingestion job not found.")
    job.cancel_requested = True
    if job.status == ProcessingStatus.QUEUED.value:
        job.status = ProcessingStatus.FAILED.value
        job.error_message = "Cancelled by administrator."
    await session.commit()
    await session.refresh(job)
    return ApiResponse(data=IngestionJobRead.model_validate(job))
