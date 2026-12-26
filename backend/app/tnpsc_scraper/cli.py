"""CLI runner for the self-hosted TNPSC updates & PYQ link scraper.

Usage:
    python -m app.tnpsc_scraper.cli scrape --dry-run
    python -m app.tnpsc_scraper.cli scrape --max-pages 10
    python -m app.tnpsc_scraper.cli diff
    python -m app.tnpsc_scraper.cli export --format json --out latest.json
    python -m app.tnpsc_scraper.cli status
"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
import sys

from app.core.config import get_settings
from app.tnpsc_scraper.exporter import serialize_csv, serialize_json
from app.tnpsc_scraper.repository import SqliteScraperRepository
from app.tnpsc_scraper.service import run_scraper_pipeline


def _build_repo() -> SqliteScraperRepository:
    return SqliteScraperRepository(get_settings().TNPSC_SCRAPER_SQLITE_PATH)


def _cmd_scrape(args: argparse.Namespace) -> int:
    repo = _build_repo()
    summary, _docs = asyncio.run(
        run_scraper_pipeline(
            repo,
            dry_run=args.dry_run,
            skip_crawl4ai=args.skip_crawl4ai,
            skip_search=args.skip_search,
            max_pages=args.max_pages,
            max_depth=args.max_depth,
            exam_group_filter=args.exam_group,
            doc_type_filter=args.doc_type,
            check_headers=args.check_headers,
            download_pdfs=args.download_pdfs,
        )
    )
    print(json.dumps(summary.model_dump(mode="json"), indent=2))
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    repo = _build_repo()
    docs, total, _ = repo.list_documents(only_new=args.only_new, limit=100000)
    content = serialize_json(docs) if args.format == "json" else serialize_csv(docs)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content, encoding="utf-8")
        print(f"Exported {total} records to {out}")
    else:
        sys.stdout.write(content)
    return 0


def _cmd_diff(_args: argparse.Namespace) -> int:
    repo = _build_repo()
    new_docs, total, last_at = repo.list_documents(only_new=True, limit=500)
    print(f"New items in latest run ({last_at.isoformat() if last_at else 'none'}): {total}")
    for doc in new_docs:
        print(f"- [{doc.doc_type}] [{doc.exam_group}] {doc.title} -> {doc.canonical_url}")
    return 0


def _cmd_status(_args: argparse.Namespace) -> int:
    repo = _build_repo()
    docs, total, last_at = repo.list_documents(limit=100000)
    runs = repo.list_runs(limit=1)
    by_type = Counter(d.doc_type for d in docs)
    by_group = Counter(d.exam_group for d in docs)
    by_year = Counter(str(d.exam_year or "unknown") for d in docs)
    payload = {
        "total_documents": total,
        "last_run_at": last_at.isoformat() if last_at else None,
        "latest_run": runs[0].model_dump(mode="json") if runs else None,
        "by_doc_type": dict(sorted(by_type.items())),
        "by_exam_group": dict(sorted(by_group.items())),
        "by_exam_year": dict(sorted(by_year.items())),
    }
    print(json.dumps(payload, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Self-hosted TNPSC updates & PYQ link scraper")
    sub = parser.add_subparsers(dest="command", required=True)

    p_scrape = sub.add_parser("scrape", help="Run discovery and 1-hop BFS crawl")
    p_scrape.add_argument("--dry-run", action="store_true")
    p_scrape.add_argument("--skip-crawl4ai", action="store_true")
    p_scrape.add_argument("--skip-search", action="store_true")
    p_scrape.add_argument("--max-pages", type=int, default=None)
    p_scrape.add_argument("--max-depth", type=int, default=None)
    p_scrape.add_argument("--exam-group", type=str, default=None)
    p_scrape.add_argument("--doc-type", type=str, default=None)
    p_scrape.add_argument("--check-headers", action="store_true")
    p_scrape.add_argument("--download-pdfs", action="store_true")
    p_scrape.set_defaults(func=_cmd_scrape)

    p_export = sub.add_parser("export", help="Export scraped records to JSON or CSV")
    p_export.add_argument("--format", choices=("json", "csv"), default="json")
    p_export.add_argument("--out", type=str, default=None)
    p_export.add_argument("--only-new", action="store_true")
    p_export.set_defaults(func=_cmd_export)

    p_diff = sub.add_parser("diff", help="Print newly discovered items from the latest run")
    p_diff.set_defaults(func=_cmd_diff)

    p_status = sub.add_parser("status", help="Print totals grouped by type, group, and year")
    p_status.set_defaults(func=_cmd_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
