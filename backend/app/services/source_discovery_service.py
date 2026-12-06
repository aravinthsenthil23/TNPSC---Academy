"""Controlled official TNPSC/Government document discovery & safe URL import service."""

import asyncio
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
import uuid

from bs4 import BeautifulSoup
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.models.knowledge import KnowledgeSource, SourceDocument, SourceSyncLog
from app.services.ingestion_pipeline_service import IngestionPipelineService
from app.services.url_security import validate_safe_external_url

logger = get_logger(__name__)

DOCUMENT_EXTENSIONS = (".pdf", ".docx", ".xlsx", ".csv", ".txt", ".md")


class SourceDiscoveryService:
    """Safely discovers and imports permitted official documents with SSRF protection."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_allowed_domains(self) -> set[str]:
        rows = list(
            (
                await self.session.execute(
                    select(KnowledgeSource.allowed_domain).where(KnowledgeSource.status == "ACTIVE")
                )
            )
            .scalars()
            .all()
        )
        return {r.lower().strip() for r in rows if r}

    async def _safe_fetch_bytes(
        self,
        url: str,
        *,
        allowed_domains: set[str],
        timeout: float = 20.0,
        max_bytes: int = 40 * 1024 * 1024,
    ) -> tuple[bytes, str, str]:
        """Fetch external URL validating every redirect hop against SSRF and domain allowlist."""
        current_url = validate_safe_external_url(url, allowed_domains=allowed_domains)
        headers = {
            "User-Agent": "TNPSCAIAcademyBot/1.0 (+educational-sync; polite-crawler)",
            "Accept": "text/html,application/pdf,application/octet-stream;q=0.9,*/*;q=0.8",
        }
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            for _hop in range(5):
                resp = await client.get(current_url, headers=headers)
                if resp.is_redirect and resp.headers.get("location"):
                    next_url = urljoin(current_url, resp.headers["location"])
                    current_url = validate_safe_external_url(
                        next_url, allowed_domains=allowed_domains
                    )
                    continue
                resp.raise_for_status()
                content = resp.content
                if len(content) > max_bytes:
                    raise ValueError("Remote document exceeds maximum allowed download size.")
                ctype = resp.headers.get("content-type", "application/octet-stream").split(";")[0]
                return content, ctype, current_url
        raise ValueError("Exceeded maximum safe redirect hops.")

    async def import_from_approved_url(
        self,
        *,
        url: str,
        title: str,
        document_type: str,
        exam_category_id: uuid.UUID | None = None,
        subject_id: uuid.UUID | None = None,
        examination_year: int | None = None,
        notification_number: str | None = None,
        actor_id: uuid.UUID | None = None,
    ) -> tuple[SourceDocument, uuid.UUID]:
        """Download an approved official document URL, store it, and create an ingestion job."""
        allowed = await self.get_allowed_domains()
        content, ctype, final_url = await self._safe_fetch_bytes(url, allowed_domains=allowed)

        parsed = urlparse(final_url)
        filename = parsed.path.rsplit("/", 1)[-1] or "document.pdf"
        if "." not in filename and "pdf" in ctype.lower():
            filename = f"{filename}.pdf"

        source = (
            await self.session.execute(
                select(KnowledgeSource).where(
                    KnowledgeSource.allowed_domain == (parsed.hostname or "").lower()
                )
            )
        ).scalars().first()

        pipeline = IngestionPipelineService(self.session)
        doc, _ver, job = await pipeline.register_uploaded_document(
            filename=filename,
            content=content,
            title=title,
            document_type=document_type,
            source_authority=source.source_authority if source else "OFFICIAL_TNPSC",
            exam_category_id=exam_category_id,
            subject_id=subject_id,
            source_url=final_url,
            notification_number=notification_number,
            examination_year=examination_year,
            source_id=source.id if source else None,
            uploaded_by=actor_id,
        )
        return doc, job.id

    async def sync_source(
        self,
        *,
        source_id: uuid.UUID,
        max_downloads: int = 5,
        actor_id: uuid.UUID | None = None,
    ) -> SourceSyncLog:
        """Discover document links on an approved source page politely and report exact outcomes."""
        source = (
            await self.session.execute(
                select(KnowledgeSource).where(KnowledgeSource.id == source_id)
            )
        ).scalar_one_or_none()
        if source is None:
            raise NotFoundError("Knowledge source not found.")

        allowed = await self.get_allowed_domains()
        discovered_links: list[tuple[str, str]] = []
        downloaded = 0
        skipped_dup = 0
        failed = 0
        errors: list[str] = []

        try:
            html_bytes, _ctype, base_url = await self._safe_fetch_bytes(
                source.source_url, allowed_domains=allowed
            )
            soup = BeautifulSoup(html_bytes.decode("utf-8", errors="replace"), "html.parser")
            seen_urls: set[str] = set()
            for anchor in soup.find_all("a", href=True):
                href = str(anchor["href"]).strip()
                abs_url = urljoin(base_url, href)
                lower_path = urlparse(abs_url).path.lower()
                if lower_path.endswith(DOCUMENT_EXTENSIONS) and abs_url not in seen_urls:
                    seen_urls.add(abs_url)
                    link_title = anchor.get_text(strip=True) or abs_url.rsplit("/", 1)[-1]
                    discovered_links.append((abs_url, link_title[:280]))

            for link_url, link_title in discovered_links[:max_downloads]:
                await asyncio.sleep(0.5)  # Polite request pacing
                try:
                    await self.import_from_approved_url(
                        url=link_url,
                        title=link_title,
                        document_type="OFFICIAL_SYLLABUS"
                        if "syllabus" in link_url.lower()
                        else "REFERENCE_DOCUMENT",
                        actor_id=actor_id,
                    )
                    downloaded += 1
                except ConflictError:
                    skipped_dup += 1
                except Exception as dl_exc:
                    failed += 1
                    errors.append(f"{link_url}: {str(dl_exc)[:180]}")

            sync_status = "SUCCESS" if failed == 0 else "PARTIAL"
        except Exception as exc:
            sync_status = "FAILED"
            failed += 1
            errors.append(f"{source.source_url}: {str(exc)[:250]}")

        source.last_synced_at = datetime.now(timezone.utc)
        source.last_sync_summary = {
            "status": sync_status,
            "discovered": len(discovered_links),
            "downloaded": downloaded,
            "skipped_duplicates": skipped_dup,
            "failed": failed,
            "errors": errors[:10],
        }
        sync_log = SourceSyncLog(
            source_id=source.id,
            status=sync_status,
            discovered_count=len(discovered_links),
            downloaded_count=downloaded,
            skipped_duplicate_count=skipped_dup,
            failed_count=failed,
            details={"errors": errors[:20]},
        )
        self.session.add(sync_log)
        await self.session.commit()
        await self.session.refresh(sync_log)
        return sync_log
