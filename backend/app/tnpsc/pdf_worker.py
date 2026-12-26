"""Offline PDF download, inspection and chunking. Keep PyMuPDF imports out of FastAPI."""

import asyncio
import hashlib
from pathlib import Path
import re
import random
import uuid

import httpx
import pymupdf
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.tnpsc import TNPSCIngestionChunk, TNPSCPaper
from app.tnpsc.discovery import canonical_official_pdf


async def download_pdf(url: str, *, staging: Path | None = None) -> tuple[Path, str]:
    canonical = canonical_official_pdf(url)
    if not canonical:
        raise ValueError("Refusing to download a non-official or non-PDF URL")
    settings = get_settings()
    directory = staging or Path(settings.TNPSC_PDF_STAGING_DIR) / "papers"
    directory.mkdir(parents=True, exist_ok=True)
    temp_path = directory / f"{uuid.uuid4().hex}.part"
    timeout = httpx.Timeout(60, connect=8)
    digest = hashlib.sha256()
    for attempt in range(3):
        size = 0
        digest = hashlib.sha256()
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
                async with client.stream("GET", canonical, headers={"User-Agent": "TNPSC-Academy-PYQ-Research/1.0"}) as response:
                    response.raise_for_status()
                    content_type = response.headers.get("content-type", "").lower()
                    if "pdf" not in content_type and "octet-stream" not in content_type:
                        raise ValueError(f"Expected PDF, received Content-Type {content_type!r}")
                    limit = settings.TNPSC_MAX_PDF_MB * 1024 * 1024
                    declared = int(response.headers.get("content-length", "0") or 0)
                    if declared > limit:
                        raise ValueError(f"PDF exceeds configured {settings.TNPSC_MAX_PDF_MB} MB limit")
                    with temp_path.open("wb") as file:
                        async for block in response.aiter_bytes(64 * 1024):
                            size += len(block)
                            if size > limit:
                                raise ValueError(f"PDF exceeds configured {settings.TNPSC_MAX_PDF_MB} MB limit")
                            digest.update(block)
                            file.write(block)
            with temp_path.open("rb") as file:
                if file.read(5) != b"%PDF-":
                    raise ValueError("Downloaded content does not have a valid PDF signature")
            break
        except httpx.HTTPError:
            temp_path.unlink(missing_ok=True)
            if attempt == 2:
                raise
            await asyncio.sleep((2 ** attempt) + random.uniform(0, 0.5))
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise
    sha = digest.hexdigest()
    target = directory / f"{sha}.pdf"
    if target.exists():
        temp_path.unlink(missing_ok=True)
    else:
        temp_path.replace(target)
    return target, sha


def inspect_and_split(path: Path, *, chunk_pages: int = 5) -> list[dict]:
    document = pymupdf.open(path)
    result: list[dict] = []
    try:
        for start in range(0, document.page_count, max(1, chunk_pages)):
            end = min(document.page_count, start + max(1, chunk_pages))
            is_scanned = False
            fonts: set[str] = set()
            for page_index in range(start, end):
                page = document.load_page(page_index)
                is_scanned |= len(page.get_text("text").strip()) < 40
                for font in page.get_fonts(full=True):
                    name = str(font[3] or "")
                    if name and re.search(r"wing|symbol|ding|bam|tab|tam|uni|ttf", name, re.I):
                        fonts.add(name)
            chunk_path = path.parent / "chunks" / path.stem / f"pages-{start+1:04d}-{end:04d}.pdf"
            chunk_path.parent.mkdir(parents=True, exist_ok=True)
            chunk = pymupdf.open()
            try:
                chunk.insert_pdf(document, from_page=start, to_page=end - 1)
                chunk.save(chunk_path)
            finally:
                chunk.close()
            result.append({"page_start": start + 1, "page_end": end, "is_scanned": is_scanned, "detected_symbol_fonts": sorted(fonts), "path": str(chunk_path)})
    finally:
        document.close()
    return result


def render_chunk_pages(path: Path, output_dir: Path, *, dpi: int = 250) -> list[Path]:
    """Render a small PDF chunk to review images for vision/OCR extraction."""
    output_dir.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open(path)
    rendered: list[Path] = []
    try:
        scale = max(1.0, min(dpi, 300)) / 72.0
        matrix = pymupdf.Matrix(scale, scale)
        for index, page in enumerate(document):
            target = output_dir / f"page-{index + 1:03d}.png"
            page.get_pixmap(matrix=matrix, alpha=False).save(target)
            rendered.append(target)
    finally:
        document.close()
    return rendered


async def chunk_paper(session: AsyncSession, paper: TNPSCPaper, *, retry_failed: bool = False) -> int:
    path, sha = await download_pdf(paper.canonical_url)
    paper.pdf_sha256 = sha
    paper.ingestion_status = "downloaded"
    doc = pymupdf.open(path)
    try:
        paper.page_count = doc.page_count
    finally:
        doc.close()
    settings = get_settings()
    rows = inspect_and_split(path, chunk_pages=settings.TNPSC_CHUNK_PAGES)
    created = 0
    for row in rows:
        existing = (await session.execute(select(TNPSCIngestionChunk).where(TNPSCIngestionChunk.paper_id == paper.id, TNPSCIngestionChunk.page_start == row["page_start"], TNPSCIngestionChunk.page_end == row["page_end"]))).scalar_one_or_none()
        if existing:
            if retry_failed and existing.status in {"failed", "needs_review"}:
                existing.status = "pending"
            continue
        session.add(TNPSCIngestionChunk(paper_id=paper.id, page_start=row["page_start"], page_end=row["page_end"], is_scanned=row["is_scanned"], detected_symbol_fonts=row["detected_symbol_fonts"]))
        created += 1
    paper.ingestion_status = "chunked"
    await session.commit()
    return created
