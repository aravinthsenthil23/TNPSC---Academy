"""JSON/CSV export writer and safe streaming PDF downloader."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
from pathlib import Path
from typing import Iterable

import httpx

from app.tnpsc_scraper.schemas import ScrapedDocument
from app.tnpsc_scraper.url_utils import is_official_tnpsc_url, normalize_canonical_url

logger = logging.getLogger(__name__)

CSV_COLUMNS = (
    "canonical_url",
    "title",
    "doc_type",
    "exam_group",
    "exam_date",
    "exam_year",
    "subject_code",
    "subject_name",
    "source_page_url",
    "discovery_source",
    "key_priority",
    "first_seen_at",
    "last_seen_at",
    "is_new",
    "http_etag",
    "http_last_modified",
    "content_length_bytes",
    "local_pdf_path",
)


def serialize_json(docs: Iterable[ScrapedDocument]) -> str:
    """Serialize documents to pretty UTF-8 JSON."""
    payload = [doc.to_export_dict() for doc in docs]
    return json.dumps(payload, ensure_ascii=False, indent=2)


def serialize_csv(docs: Iterable[ScrapedDocument]) -> str:
    """Serialize documents to RFC-4180 UTF-8 CSV."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    for doc in docs:
        row = doc.to_export_dict()
        writer.writerow({col: row.get(col) for col in CSV_COLUMNS})
    return buf.getvalue()


def write_exports(
    docs: list[ScrapedDocument],
    export_dir: str | Path,
    *,
    timestamp_tag: str | None = None,
) -> tuple[Path, Path]:
    """Write `latest.json` and `latest.csv` (and optional timestamped archives)."""
    out_dir = Path(export_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_text = serialize_json(docs)
    csv_text = serialize_csv(docs)

    latest_json = out_dir / "latest.json"
    latest_csv = out_dir / "latest.csv"
    latest_json.write_text(json_text, encoding="utf-8")
    latest_csv.write_text(csv_text, encoding="utf-8")

    if timestamp_tag:
        (out_dir / f"tnpsc_{timestamp_tag}.json").write_text(json_text, encoding="utf-8")
        (out_dir / f"tnpsc_{timestamp_tag}.csv").write_text(csv_text, encoding="utf-8")
    return latest_json, latest_csv


def _safe_pdf_filename(canonical_url: str) -> str:
    digest = hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()[:16]
    return f"{digest}.pdf"


async def check_head_metadata(
    doc: ScrapedDocument,
    *,
    client: httpx.AsyncClient,
) -> tuple[str | None, str | None, int | None]:
    """Polite HEAD request returning (etag, last_modified, content_length)."""
    if not is_official_tnpsc_url(doc.canonical_url):
        return None, None, None
    try:
        resp = await client.head(doc.canonical_url, follow_redirects=False)
        if resp.status_code >= 400 or resp.status_code in {301, 302, 303, 307, 308}:
            return None, None, None
        etag = resp.headers.get("etag")
        last_mod = resp.headers.get("last-modified")
        cl = resp.headers.get("content-length")
        size = int(cl) if cl and cl.isdigit() else None
        return etag, last_mod, size
    except Exception:
        return None, None, None


async def download_pdf(
    url: str,
    dest_dir: str | Path,
    *,
    max_pdf_mb: int = 50,
    client: httpx.AsyncClient | None = None,
) -> tuple[Path, str | None, str | None, int]:
    """Stream-download an official TNPSC PDF with strict host, size, and magic-byte checks."""
    canonical = normalize_canonical_url(url)
    if not canonical:
        raise ValueError(f"Refusing to download non-TNPSC URL: {url}")

    max_bytes = max(1, max_pdf_mb) * 1024 * 1024
    pdf_dir = Path(dest_dir)
    pdf_dir.mkdir(parents=True, exist_ok=True)
    target = pdf_dir / _safe_pdf_filename(canonical)

    owns_client = client is None
    http_client = client or httpx.AsyncClient(timeout=30.0, follow_redirects=False)
    try:
        async with http_client.stream("GET", canonical) as resp:
            if resp.status_code in {301, 302, 303, 307, 308}:
                loc = resp.headers.get("location") or ""
                if not normalize_canonical_url(loc, base_url=canonical):
                    raise ValueError(f"Refusing redirect off tnpsc.gov.in: {loc}")
                raise ValueError(f"Redirected response requires explicit follow: {loc}")
            resp.raise_for_status()

            content_length_raw = resp.headers.get("content-length")
            if content_length_raw and content_length_raw.isdigit() and int(content_length_raw) > max_bytes:
                raise ValueError(f"PDF exceeds max size limit ({max_pdf_mb} MB)")

            content_type = (resp.headers.get("content-type") or "").lower()
            total = 0
            first_bytes = b""
            tmp_target = target.with_suffix(".pdf.part")
            try:
                with tmp_target.open("wb") as handle:
                    async for chunk in resp.aiter_bytes(chunk_size=65536):
                        if not chunk:
                            continue
                        if not first_bytes:
                            first_bytes = chunk[:8]
                            if not first_bytes.startswith(b"%PDF-"):
                                raise ValueError("Downloaded payload failed %PDF- magic byte verification")
                        total += len(chunk)
                        if total > max_bytes:
                            raise ValueError(f"PDF stream exceeded max size limit ({max_pdf_mb} MB)")
                        handle.write(chunk)
                if not first_bytes.startswith(b"%PDF-"):
                    if "pdf" not in content_type:
                        raise ValueError("Downloaded payload is empty or not a valid PDF")
                tmp_target.replace(target)
            except Exception:
                if tmp_target.exists():
                    tmp_target.unlink()
                raise

            etag = resp.headers.get("etag")
            last_mod = resp.headers.get("last-modified")
            return target, etag, last_mod, total
    finally:
        if owns_client:
            await http_client.aclose()
