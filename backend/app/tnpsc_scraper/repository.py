"""Repository abstraction supporting SQLAlchemy (PostgreSQL/aiosqlite) and standalone SQLite."""

from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tnpsc_scraper import TNPSCScrapedDocument, TNPSCScrapeRun
from app.tnpsc_scraper.schemas import ScrapedDocument, ScrapeRunSummary


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _prefer_final_filter(docs: list[ScrapedDocument]) -> list[ScrapedDocument]:
    """For each (exam_group, exam_date, subject_code/name) keep highest key_priority."""
    best: dict[tuple[str, str, str], ScrapedDocument] = {}
    others: list[ScrapedDocument] = []
    for doc in docs:
        if doc.doc_type not in {"final_key", "tentative_key"}:
            others.append(doc)
            continue
        key = (
            doc.exam_group,
            doc.exam_date.isoformat() if doc.exam_date else str(doc.exam_year or ""),
            (doc.subject_code or doc.subject_name or doc.title[:40]).lower(),
        )
        current = best.get(key)
        if current is None or doc.key_priority > current.key_priority:
            best[key] = doc
    return list(best.values()) + others


class SqlAlchemyScraperRepository:
    """Async repository backed by the app's existing SQLAlchemy database."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def start_run(self) -> uuid.UUID:
        run = TNPSCScrapeRun(started_at=_utcnow(), status="running")
        self.session.add(run)
        await self.session.commit()
        return run.id

    async def finish_run(
        self,
        run_id: uuid.UUID,
        *,
        status: str,
        sources_used: list[str],
        pages_crawled: int,
        total_found: int,
        new_found: int,
        updated_found: int,
        errors: list[dict[str, str]],
    ) -> ScrapeRunSummary:
        run = await self.session.get(TNPSCScrapeRun, run_id)
        if run is None:
            raise ValueError(f"Scrape run not found: {run_id}")
        run.finished_at = _utcnow()
        run.status = status
        run.sources_used = sources_used
        run.pages_crawled = pages_crawled
        run.total_found = total_found
        run.new_found = new_found
        run.updated_found = updated_found
        run.error_count = len(errors)
        run.error_summary = errors[:50]
        await self.session.commit()
        return self._run_to_schema(run)

    async def upsert_documents(
        self,
        run_id: uuid.UUID,
        docs: list[ScrapedDocument],
    ) -> tuple[int, int, list[ScrapedDocument]]:
        now = _utcnow()
        new_count = 0
        updated_count = 0
        persisted: list[ScrapedDocument] = []

        for doc in docs:
            existing = await self.session.scalar(
                select(TNPSCScrapedDocument).where(
                    TNPSCScrapedDocument.canonical_url == doc.canonical_url
                )
            )
            if existing is None:
                row = TNPSCScrapedDocument(
                    canonical_url=doc.canonical_url,
                    title=doc.title,
                    doc_type=doc.doc_type,
                    exam_group=doc.exam_group,
                    exam_date=doc.exam_date,
                    exam_year=doc.exam_year,
                    subject_code=doc.subject_code,
                    subject_name=doc.subject_name,
                    source_page_url=doc.source_page_url,
                    discovery_source=doc.discovery_source,
                    key_priority=doc.key_priority,
                    first_seen_at=now,
                    last_seen_at=now,
                    first_seen_run_id=run_id,
                    last_seen_run_id=run_id,
                    is_new=True,
                    http_etag=doc.http_etag,
                    http_last_modified=doc.http_last_modified,
                    content_length_bytes=doc.content_length_bytes,
                    local_pdf_path=doc.local_pdf_path,
                )
                self.session.add(row)
                new_count += 1
                persisted.append(self._doc_to_schema(row))
            else:
                changed = False
                if doc.http_etag and doc.http_etag != existing.http_etag:
                    existing.http_etag = doc.http_etag
                    changed = True
                if doc.http_last_modified and doc.http_last_modified != existing.http_last_modified:
                    existing.http_last_modified = doc.http_last_modified
                    changed = True
                if doc.content_length_bytes is not None and doc.content_length_bytes != existing.content_length_bytes:
                    existing.content_length_bytes = doc.content_length_bytes
                    changed = True
                if doc.local_pdf_path and doc.local_pdf_path != existing.local_pdf_path:
                    existing.local_pdf_path = doc.local_pdf_path
                    changed = True
                if doc.title and doc.title != existing.title and len(doc.title) > len(existing.title):
                    existing.title = doc.title
                    changed = True
                if doc.key_priority > existing.key_priority:
                    existing.doc_type = doc.doc_type
                    existing.key_priority = doc.key_priority
                    changed = True
                existing.last_seen_at = now
                existing.last_seen_run_id = run_id
                existing.is_new = False
                if changed:
                    updated_count += 1
                persisted.append(self._doc_to_schema(existing))

        await self.session.commit()
        return new_count, updated_count, persisted

    async def list_documents(
        self,
        *,
        doc_type: str | None = None,
        exam_group: str | None = None,
        exam_year: int | None = None,
        q: str | None = None,
        only_new_since_run: str | None = None,
        prefer_final: bool = False,
        page: int = 1,
        limit: int = 30,
    ) -> tuple[list[ScrapedDocument], int, datetime | None]:
        stmt = select(TNPSCScrapedDocument)
        if doc_type:
            stmt = stmt.where(TNPSCScrapedDocument.doc_type == doc_type)
        if exam_group:
            stmt = stmt.where(TNPSCScrapedDocument.exam_group == exam_group)
        if exam_year is not None:
            stmt = stmt.where(TNPSCScrapedDocument.exam_year == exam_year)
        if q:
            pat = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    TNPSCScrapedDocument.title.ilike(pat),
                    TNPSCScrapedDocument.subject_name.ilike(pat),
                    TNPSCScrapedDocument.subject_code.ilike(pat),
                )
            )
        if only_new_since_run:
            try:
                run_uuid = uuid.UUID(only_new_since_run)
                stmt = stmt.where(TNPSCScrapedDocument.first_seen_run_id == run_uuid)
            except ValueError:
                stmt = stmt.where(TNPSCScrapedDocument.is_new.is_(True))

        stmt = stmt.order_by(
            TNPSCScrapedDocument.exam_date.desc().nullslast(),
            TNPSCScrapedDocument.first_seen_at.desc(),
        )
        all_rows = list((await self.session.execute(stmt)).scalars().all())
        docs = [self._doc_to_schema(row) for row in all_rows]
        if prefer_final:
            docs = _prefer_final_filter(docs)
        total = len(docs)
        start = max(0, (page - 1) * limit)
        last_run = await self.session.scalar(
            select(func.max(TNPSCScrapeRun.finished_at))
        )
        return docs[start : start + limit], total, last_run

    async def list_runs(self, *, limit: int = 20) -> list[ScrapeRunSummary]:
        rows = (
            await self.session.execute(
                select(TNPSCScrapeRun).order_by(TNPSCScrapeRun.started_at.desc()).limit(limit)
            )
        ).scalars().all()
        return [self._run_to_schema(r) for r in rows]

    @staticmethod
    def _doc_to_schema(row: TNPSCScrapedDocument) -> ScrapedDocument:
        return ScrapedDocument(
            canonical_url=row.canonical_url,
            title=row.title,
            doc_type=row.doc_type,  # type: ignore[arg-type]
            exam_group=row.exam_group,  # type: ignore[arg-type]
            exam_date=row.exam_date,
            exam_year=row.exam_year,
            subject_code=row.subject_code,
            subject_name=row.subject_name,
            source_page_url=row.source_page_url,
            discovery_source=row.discovery_source,  # type: ignore[arg-type]
            key_priority=row.key_priority,
            first_seen_at=row.first_seen_at,
            last_seen_at=row.last_seen_at,
            is_new=row.is_new,
            http_etag=row.http_etag,
            http_last_modified=row.http_last_modified,
            content_length_bytes=row.content_length_bytes,
            local_pdf_path=row.local_pdf_path,
        )

    @staticmethod
    def _run_to_schema(run: TNPSCScrapeRun) -> ScrapeRunSummary:
        return ScrapeRunSummary(
            id=str(run.id),
            started_at=run.started_at,
            finished_at=run.finished_at,
            status=run.status,
            sources_used=list(run.sources_used or []),
            pages_crawled=run.pages_crawled,
            total_found=run.total_found,
            new_found=run.new_found,
            updated_found=run.updated_found,
            error_count=run.error_count,
            error_summary=list(run.error_summary or []),
        )


class SqliteScraperRepository:
    """Zero-dependency SQLite fallback repository for standalone CLI usage."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tnpsc_scrape_runs (
                    id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    status TEXT NOT NULL,
                    sources_used TEXT NOT NULL DEFAULT '[]',
                    pages_crawled INTEGER NOT NULL DEFAULT 0,
                    total_found INTEGER NOT NULL DEFAULT 0,
                    new_found INTEGER NOT NULL DEFAULT 0,
                    updated_found INTEGER NOT NULL DEFAULT 0,
                    error_count INTEGER NOT NULL DEFAULT 0,
                    error_summary TEXT NOT NULL DEFAULT '[]'
                );
                CREATE TABLE IF NOT EXISTS tnpsc_scraped_documents (
                    canonical_url TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    doc_type TEXT NOT NULL,
                    exam_group TEXT NOT NULL,
                    exam_date TEXT,
                    exam_year INTEGER,
                    subject_code TEXT,
                    subject_name TEXT,
                    source_page_url TEXT NOT NULL,
                    discovery_source TEXT NOT NULL,
                    key_priority INTEGER NOT NULL DEFAULT 0,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    first_seen_run_id TEXT,
                    last_seen_run_id TEXT,
                    is_new INTEGER NOT NULL DEFAULT 1,
                    http_etag TEXT,
                    http_last_modified TEXT,
                    content_length_bytes INTEGER,
                    local_pdf_path TEXT
                );
                """
            )

    def start_run(self) -> str:
        run_id = str(uuid.uuid4())
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO tnpsc_scrape_runs (id, started_at, status) VALUES (?, ?, ?)",
                (run_id, _utcnow().isoformat(), "running"),
            )
        return run_id

    def finish_run(
        self,
        run_id: str,
        *,
        status: str,
        sources_used: list[str],
        pages_crawled: int,
        total_found: int,
        new_found: int,
        updated_found: int,
        errors: list[dict[str, str]],
    ) -> ScrapeRunSummary:
        finished = _utcnow()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE tnpsc_scrape_runs
                SET finished_at=?, status=?, sources_used=?, pages_crawled=?,
                    total_found=?, new_found=?, updated_found=?, error_count=?, error_summary=?
                WHERE id=?
                """,
                (
                    finished.isoformat(),
                    status,
                    json.dumps(sources_used),
                    pages_crawled,
                    total_found,
                    new_found,
                    updated_found,
                    len(errors),
                    json.dumps(errors[:50]),
                    run_id,
                ),
            )
            row = conn.execute("SELECT * FROM tnpsc_scrape_runs WHERE id=?", (run_id,)).fetchone()
        return self._row_to_run(row)

    def upsert_documents(self, run_id: str, docs: list[ScrapedDocument]) -> tuple[int, int, list[ScrapedDocument]]:
        now = _utcnow().isoformat()
        new_count = 0
        updated_count = 0
        with self._connect() as conn:
            for doc in docs:
                existing = conn.execute(
                    "SELECT * FROM tnpsc_scraped_documents WHERE canonical_url=?",
                    (doc.canonical_url,),
                ).fetchone()
                if existing is None:
                    conn.execute(
                        """
                        INSERT INTO tnpsc_scraped_documents (
                            canonical_url, title, doc_type, exam_group, exam_date, exam_year,
                            subject_code, subject_name, source_page_url, discovery_source,
                            key_priority, first_seen_at, last_seen_at, first_seen_run_id,
                            last_seen_run_id, is_new, http_etag, http_last_modified,
                            content_length_bytes, local_pdf_path
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
                        """,
                        (
                            doc.canonical_url,
                            doc.title,
                            doc.doc_type,
                            doc.exam_group,
                            doc.exam_date.isoformat() if doc.exam_date else None,
                            doc.exam_year,
                            doc.subject_code,
                            doc.subject_name,
                            doc.source_page_url,
                            doc.discovery_source,
                            doc.key_priority,
                            now,
                            now,
                            run_id,
                            run_id,
                            doc.http_etag,
                            doc.http_last_modified,
                            doc.content_length_bytes,
                            doc.local_pdf_path,
                        ),
                    )
                    new_count += 1
                else:
                    changed = bool(
                        (doc.http_etag and doc.http_etag != existing["http_etag"])
                        or (doc.http_last_modified and doc.http_last_modified != existing["http_last_modified"])
                        or (doc.local_pdf_path and doc.local_pdf_path != existing["local_pdf_path"])
                    )
                    conn.execute(
                        """
                        UPDATE tnpsc_scraped_documents
                        SET last_seen_at=?, last_seen_run_id=?, is_new=0,
                            http_etag=COALESCE(?, http_etag),
                            http_last_modified=COALESCE(?, http_last_modified),
                            content_length_bytes=COALESCE(?, content_length_bytes),
                            local_pdf_path=COALESCE(?, local_pdf_path)
                        WHERE canonical_url=?
                        """,
                        (
                            now,
                            run_id,
                            doc.http_etag,
                            doc.http_last_modified,
                            doc.content_length_bytes,
                            doc.local_pdf_path,
                            doc.canonical_url,
                        ),
                    )
                    if changed:
                        updated_count += 1
        persisted, _, _ = self.list_documents(limit=10000)
        return new_count, updated_count, persisted

    def list_documents(
        self,
        *,
        doc_type: str | None = None,
        exam_group: str | None = None,
        exam_year: int | None = None,
        q: str | None = None,
        only_new: bool = False,
        prefer_final: bool = False,
        limit: int = 100,
    ) -> tuple[list[ScrapedDocument], int, datetime | None]:
        clauses: list[str] = []
        params: list[Any] = []
        if doc_type:
            clauses.append("doc_type=?")
            params.append(doc_type)
        if exam_group:
            clauses.append("exam_group=?")
            params.append(exam_group)
        if exam_year is not None:
            clauses.append("exam_year=?")
            params.append(exam_year)
        if q:
            clauses.append("(LOWER(title) LIKE ? OR LOWER(COALESCE(subject_name,'')) LIKE ?)")
            pat = f"%{q.strip().lower()}%"
            params.extend([pat, pat])
        if only_new:
            clauses.append("is_new=1")

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM tnpsc_scraped_documents {where} ORDER BY COALESCE(exam_date, '') DESC, first_seen_at DESC",
                params,
            ).fetchall()
            last_run_row = conn.execute("SELECT MAX(finished_at) AS last_at FROM tnpsc_scrape_runs").fetchone()
        docs = [self._row_to_doc(r) for r in rows]
        if prefer_final:
            docs = _prefer_final_filter(docs)
        last_at = (
            datetime.fromisoformat(last_run_row["last_at"])
            if last_run_row and last_run_row["last_at"]
            else None
        )
        return docs[:limit], len(docs), last_at

    def list_runs(self, *, limit: int = 20) -> list[ScrapeRunSummary]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tnpsc_scrape_runs ORDER BY started_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._row_to_run(r) for r in rows]

    @staticmethod
    def _row_to_doc(row: sqlite3.Row) -> ScrapedDocument:
        return ScrapedDocument(
            canonical_url=row["canonical_url"],
            title=row["title"],
            doc_type=row["doc_type"],
            exam_group=row["exam_group"],
            exam_date=date.fromisoformat(row["exam_date"]) if row["exam_date"] else None,
            exam_year=row["exam_year"],
            subject_code=row["subject_code"],
            subject_name=row["subject_name"],
            source_page_url=row["source_page_url"],
            discovery_source=row["discovery_source"],
            key_priority=row["key_priority"],
            first_seen_at=datetime.fromisoformat(row["first_seen_at"]),
            last_seen_at=datetime.fromisoformat(row["last_seen_at"]),
            is_new=bool(row["is_new"]),
            http_etag=row["http_etag"],
            http_last_modified=row["http_last_modified"],
            content_length_bytes=row["content_length_bytes"],
            local_pdf_path=row["local_pdf_path"],
        )

    @staticmethod
    def _row_to_run(row: sqlite3.Row) -> ScrapeRunSummary:
        return ScrapeRunSummary(
            id=row["id"],
            started_at=datetime.fromisoformat(row["started_at"]),
            finished_at=datetime.fromisoformat(row["finished_at"]) if row["finished_at"] else None,
            status=row["status"],
            sources_used=json.loads(row["sources_used"] or "[]"),
            pages_crawled=row["pages_crawled"],
            total_found=row["total_found"],
            new_found=row["new_found"],
            updated_found=row["updated_found"],
            error_count=row["error_count"],
            error_summary=json.loads(row["error_summary"] or "[]"),
        )
