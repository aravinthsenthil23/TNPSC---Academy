"""Student-facing published knowledge search and authorized document preview endpoints."""

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_approved_verified_user
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.knowledge import ContentReviewStatus, SourceDocument
from app.schemas.common import ApiResponse
from app.schemas.knowledge import KnowledgeSearchRequest, SourceDocumentRead
from app.services.rag_retrieval_service import RAGRetrievalService
from app.services.storage_service import StorageService

router = APIRouter(prefix="/knowledge", tags=["Student Knowledge Retrieval"])


@router.post("/search", response_model=ApiResponse[dict])
async def search_published_knowledge(
    payload: KnowledgeSearchRequest,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    """Hybrid search strictly limited to verified and published knowledge documents."""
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
        allow_unpublished=False,  # Hard security gate: students never see draft/archived content
        generate_grounded_answer=False,
    )
    return ApiResponse(data=result)


@router.get("/documents/{document_id}", response_model=ApiResponse[SourceDocumentRead])
async def get_published_document(
    document_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SourceDocumentRead]:
    """Retrieve metadata for a published & verified document only."""
    doc = (
        await session.execute(
            select(SourceDocument).where(
                SourceDocument.id == document_id,
                SourceDocument.publication_status == ContentReviewStatus.PUBLISHED.value,
                SourceDocument.verification_status == ContentReviewStatus.VERIFIED.value,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Published document not found.")
    return ApiResponse(data=SourceDocumentRead.model_validate(doc))


@router.get("/documents/{document_id}/preview")
async def preview_published_document(
    document_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Stream original bytes of a published & verified document from private MinIO storage."""
    doc = (
        await session.execute(
            select(SourceDocument).where(
                SourceDocument.id == document_id,
                SourceDocument.publication_status == ContentReviewStatus.PUBLISHED.value,
                SourceDocument.verification_status == ContentReviewStatus.VERIFIED.value,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Published document not found.")

    stored = StorageService().read_knowledge_document(doc.storage_path)
    if stored is None:
        raise NotFoundError("Document file could not be loaded from private storage.")
    data, _ = stored
    return Response(
        content=data,
        media_type=doc.mime_type,
        headers={"Content-Disposition": f'inline; filename="{doc.title[:80]}"'},
    )
