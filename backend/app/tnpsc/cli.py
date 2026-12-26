"""Resumable local CLI: python -m app.tnpsc.cli {seed|discover|chunk|extract|import-jsonl|status}."""

import argparse
import asyncio
import json
import re
from pathlib import Path
import uuid

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.db.session import get_engine
from app.models.tnpsc import TNPSCIngestionChunk, TNPSCPaper, TNPSCQuestion
from app.models.tnpsc import TNPSCQuestionAppearance
from app.tnpsc.discovery import TNPSCDiscovery
from app.tnpsc.exam_json_import import import_exam_questions
from app.tnpsc.extractor import GeminiVisionExtractor, persist_extraction
from app.tnpsc.normalize import normalized_question_hash, normalize_text
from app.tnpsc.pdf_worker import chunk_paper
from app.tnpsc.schemas import ChunkExtractionResult

SEED_REPO = "https://api.github.com/repos/prophecy10/TNPSC-Group-4/git/trees/main?recursive=1"
ATTRIBUTION = "CC BY-SA 4.0 — prophecy10/TNPSC-Group-4"


def session_maker():
    return async_sessionmaker(get_engine(), expire_on_commit=False)


def _walk_records(value):
    if isinstance(value, dict):
        # Inspect actual upstream keys; recognize question rows from their field names.
        keys = {re.sub(r"[^a-z]", "", str(k).lower()) for k in value}
        if any("question" in key for key in keys) or (keys.intersection({"q", "questiontext"}) and keys.intersection({"o", "options", "option"})):
            yield value
        for child in value.values():
            yield from _walk_records(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_records(child)


async def seed(dry_run: bool) -> None:
    async with httpx.AsyncClient(timeout=45, follow_redirects=True, headers={"Accept": "application/vnd.github+json", "User-Agent": "TNPSC-Academy-PYQ-seed"}) as client:
        response = await client.get(SEED_REPO); response.raise_for_status(); tree = response.json()
        files = [row["path"] for row in tree.get("tree", []) if re.fullmatch(r"data/gen_.*\.json", row.get("path", ""))]
        if not files:
            raise RuntimeError("No data/gen_*.json files found. Confirm the upstream default branch and data license.")
        factory = session_maker()
        async with factory() as session:
            count = 0
            for path in files:
                raw = await client.get(f"https://raw.githubusercontent.com/prophecy10/TNPSC-Group-4/main/{path}"); raw.raise_for_status()
                data = raw.json()
                # Log the observed top-level schema before applying dynamic key matching.
                print(json.dumps({"seed_file": path, "root_type": type(data).__name__, "root_keys": sorted(data.keys()) if isinstance(data, dict) else [], "first_record_keys": sorted(next(_walk_records(data), {}).keys())}, ensure_ascii=False))
                year_match = re.search(r"20\d{2}", Path(path).stem)
                year = int(year_match.group(0)) if year_match else None
                canonical = f"https://github.com/prophecy10/TNPSC-Group-4/blob/main/{path}"
                paper = (await session.execute(select(TNPSCPaper).where(TNPSCPaper.canonical_url == canonical))).scalar_one_or_none()
                if paper is None and not dry_run:
                    paper = TNPSCPaper(canonical_url=canonical, exam="Group IV", year=year, paper_name=f"TNPSC Group IV {year or 'PYQ'} open seed", key_status="final", source_type="github_prophecy10", license_attribution=ATTRIBUTION, ingestion_status="completed")
                    session.add(paper); await session.flush()
                file_count = 0
                for row in _walk_records(data):
                    # Field matching uses observed key names and token meaning instead of fixed schema paths.
                    def field(tokens: tuple[str, ...], *, exclude: tuple[str, ...] = ()):
                        for key, value in row.items():
                            normalized_key = re.sub(r"[^a-z]", "", str(key).lower())
                            if all(token in normalized_key for token in tokens) and not any(token in normalized_key for token in exclude):
                                return value
                        return None
                    base_q = field(("question",), exclude=("number", "no")) or row.get("q")
                    en = field(("question", "en")) or field(("question", "english")) or (base_q if isinstance(base_q, str) and not re.search(r"[\u0b80-\u0bff]", base_q) else None)
                    ta = field(("question", "ta")) or field(("question", "tamil")) or (base_q if isinstance(base_q, str) and re.search(r"[\u0b80-\u0bff]", base_q) else None)
                    if not isinstance(en, str) and not isinstance(ta, str):
                        continue
                    option_obj = field(("option",))
                    options = {}
                    if isinstance(option_obj, list):
                        option_obj = {label: value for label, value in zip("ABCD", option_obj)}
                    if option_obj is None and isinstance(row.get("o"), list):
                        option_obj = {label: value for label, value in zip("ABCD", row["o"])}
                    if isinstance(option_obj, dict):
                        for label in "ABCD":
                            value = option_obj.get(label) or option_obj.get(label.lower())
                            if isinstance(value, str): options[label] = {"en": normalize_text(value), "ta": None}
                            elif isinstance(value, dict): options[label] = {"en": normalize_text(value.get("en") or value.get("english")), "ta": normalize_text(value.get("ta") or value.get("tamil"))}
                    for label in "ABCD":
                        value = field(("option", label.lower()))
                        if isinstance(value, str): options.setdefault(label, {"en": normalize_text(value), "ta": None})
                    answer = field(("answer",)) or field(("correct",)) or row.get("a")
                    if isinstance(answer, int) and 0 <= answer < 4: answer = "ABCD"[answer]
                    answer = str(answer).strip().upper()[:1] if answer is not None else None
                    if answer not in {"A", "B", "C", "D"}: answer = None
                    qno = field(("question", "number")) or field(("question", "no")) or field(("qno",)) or field(("number",))
                    try: qno = int(qno) if qno is not None else file_count + 1
                    except (TypeError, ValueError): qno = file_count + 1
                    qhash = normalized_question_hash(en, ta, fallback=f"{path}:{qno}")
                    count += 1
                    file_count += 1
                    print(json.dumps({"file": path, "question_keys": sorted(row.keys()), "preview": str(en or ta)[:120]}, ensure_ascii=False))
                    if not dry_run and paper is not None:
                        question = (await session.execute(select(TNPSCQuestion).where(TNPSCQuestion.normalized_hash == qhash))).scalar_one_or_none()
                        reasons = []
                        if not en and not ta: reasons.append("empty_question")
                        for label in "ABCD":
                            value = options.get(label)
                            if not value or not (value.get("en") or value.get("ta")): reasons.append(f"missing_option_{label}")
                        if answer is None: reasons.append("missing_tick_mark")
                        if question is None:
                            question = TNPSCQuestion(slug=f"TNPSC-G4-{year or 'UNK'}-{qhash[:10]}", normalized_hash=qhash, question_en=normalize_text(en), question_ta=normalize_text(ta), options=options, correct_option=answer, key_status="final" if answer else "tentative", needs_review=bool(reasons), review_reasons=reasons)
                            session.add(question); await session.flush()
                        elif answer and question.key_status == "tentative":
                            question.correct_option = answer; question.key_status = "final"
                        appearance_match = TNPSCQuestionAppearance.q_no == qno if qno is not None else TNPSCQuestionAppearance.q_no.is_(None)
                        if not (await session.execute(select(TNPSCQuestionAppearance.id).where(TNPSCQuestionAppearance.paper_id == paper.id, appearance_match, TNPSCQuestionAppearance.question_id == question.id))).scalar_one_or_none():
                            session.add(TNPSCQuestionAppearance(question_id=question.id, paper_id=paper.id, q_no=qno))
            print(f"Inspected {len(files)} licensed seed files; {count} question-like records. Dry run={dry_run}.")
            if not dry_run: await session.commit()


async def discover(args) -> None:
    adapter = TNPSCDiscovery()
    rows = await adapter.search(skip_search=args.skip_search)
    rows += await adapter.crawl_indexes(skip_crawl4ai=args.skip_crawl4ai)
    unique = {}
    for row in rows:
        previous = unique.get(row["canonical_url"])
        if previous is None or (row["key_status"] == "final" and previous["key_status"] != "final"):
            unique[row["canonical_url"]] = row
    print(f"Discovered {len(unique)} unique official TNPSC PDFs")
    for row in sorted(unique.values(), key=lambda item: (item["key_status"] != "final", item["exam"], -(item["year"] or 0), item["paper_name"])): print(json.dumps(row, ensure_ascii=False))
    if args.dry_run: return
    factory = session_maker()
    async with factory() as session:
        for row in unique.values():
            existing = (await session.execute(select(TNPSCPaper).where(TNPSCPaper.canonical_url == row["canonical_url"]))).scalar_one_or_none()
            if existing:
                if row["key_status"] == "final": existing.key_status = "final"
                continue
            session.add(TNPSCPaper(**row))
        await session.commit()


async def chunk(args) -> None:
    factory = session_maker()
    async with factory() as session:
        stmt = select(TNPSCPaper).where(TNPSCPaper.ingestion_status.in_(["discovered", "failed", "partial"]))
        if args.exam: stmt = stmt.where(TNPSCPaper.exam == args.exam)
        if args.limit_papers: stmt = stmt.limit(args.limit_papers)
        papers = (await session.execute(stmt.order_by(TNPSCPaper.year.desc().nullslast()))).scalars().all()
        for paper in papers:
            try:
                count = await chunk_paper(session, paper, retry_failed=args.retry_failed)
                print(f"{paper.paper_name}: added {count} chunks ({paper.page_count} pages)")
            except Exception as exc:
                paper.ingestion_status = "failed"
                await session.commit()
                print(f"ERROR {paper.canonical_url}: {exc}")


async def extract(args) -> None:
    settings = get_settings()
    factory = session_maker()
    async with factory() as session:
        stmt = select(TNPSCIngestionChunk, TNPSCPaper).join(TNPSCPaper).where(TNPSCIngestionChunk.status == "pending")
        if args.retry_failed or args.use_retry_model:
            stmt = select(TNPSCIngestionChunk, TNPSCPaper).join(TNPSCPaper).where(TNPSCIngestionChunk.status.in_(["failed", "needs_review"]))
        if args.limit_chunks: stmt = stmt.limit(args.limit_chunks)
        rows = (await session.execute(stmt.order_by(TNPSCIngestionChunk.paper_id, TNPSCIngestionChunk.page_start))).all()
        extractor = GeminiVisionExtractor()
        for chunk_row, paper in rows:
            path = Path(settings.TNPSC_PDF_STAGING_DIR) / "papers" / "chunks" / paper.pdf_sha256 / f"pages-{chunk_row.page_start:04d}-{chunk_row.page_end:04d}.pdf"
            if not path.is_file():
                chunk_row.status = "failed"; chunk_row.last_error = "Chunk PDF missing from staging"; await session.commit(); continue
            models = [settings.GEMINI_MODEL]
            if args.use_retry_model and settings.GEMINI_RETRY_MODEL:
                models = [settings.GEMINI_RETRY_MODEL]
            try:
                chunk_row.status = "extracting"; chunk_row.attempts += 1; await session.commit()
                result, raw = await extractor.extract(path.read_bytes(), page_start=chunk_row.page_start, page_end=chunk_row.page_end, model=models[0])
                checkpoint = Path(settings.TNPSC_PDF_STAGING_DIR) / "checkpoints" / f"{chunk_row.id}.jsonl"
                checkpoint.parent.mkdir(parents=True, exist_ok=True)
                with checkpoint.open("a", encoding="utf-8") as file:
                    file.write(json.dumps({"chunk_id": str(chunk_row.id), "paper_id": str(paper.id), "model": models[0], "raw": raw}, ensure_ascii=False) + "\n")
                chunk_row.raw_checkpoint_path = str(checkpoint); chunk_row.model_used = models[0]
                await persist_extraction(session, paper, chunk_row, result)
                print(f"Extracted {paper.paper_name}, pages {chunk_row.page_start}-{chunk_row.page_end}: {len(result.questions)} questions")
            except Exception as exc:
                chunk_row.status = "pending" if "quota exhausted" in str(exc).lower() else "failed"
                chunk_row.last_error = str(exc)[:2000]; await session.commit()
                print(f"ERROR chunk {chunk_row.id}: {exc}")
                if chunk_row.status == "pending": break
        for paper in (await session.execute(select(TNPSCPaper))).scalars().all():
            statuses = (await session.execute(select(TNPSCIngestionChunk.status).where(TNPSCIngestionChunk.paper_id == paper.id))).scalars().all()
            if statuses and all(value == "done" for value in statuses): paper.ingestion_status = "completed"
            elif any(value in {"failed", "needs_review"} for value in statuses): paper.ingestion_status = "partial"
        await session.commit()


async def dry_run_extract(args) -> None:
    factory = session_maker()
    async with factory() as session:
        statuses = ["pending"] if not (args.retry_failed or args.use_retry_model) else ["failed", "needs_review"]
        stmt = select(TNPSCIngestionChunk.id).where(TNPSCIngestionChunk.status.in_(statuses))
        if args.limit_chunks: stmt = stmt.limit(args.limit_chunks)
        ids = (await session.execute(stmt)).scalars().all()
        print(f"Dry run: {len(ids)} chunks would be extracted; no API requests or database writes performed.")


async def import_jsonl(path: Path) -> None:
    factory = session_maker()
    async with factory() as session:
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip(): continue
            row = json.loads(line)
            chunk_id = row.get("chunk_id")
            chunk = await session.get(TNPSCIngestionChunk, chunk_id) if chunk_id else None
            paper = None
            if chunk:
                paper = await session.get(TNPSCPaper, chunk.paper_id)
            else:
                paper_key = row.get("paper_id")
                try: paper = await session.get(TNPSCPaper, uuid.UUID(str(paper_key))) if paper_key else None
                except (ValueError, TypeError): paper = None
                if paper is None and row.get("canonical_url"):
                    paper = (await session.execute(select(TNPSCPaper).where(TNPSCPaper.canonical_url == row["canonical_url"]))).scalar_one_or_none()
                if paper is None: raise ValueError(f"JSONL line {line_no}: unknown/missing paper_id or canonical_url")
                start, end = int(row.get("page_start", 1)), int(row.get("page_end", row.get("page_start", 1)))
                chunk = (await session.execute(select(TNPSCIngestionChunk).where(TNPSCIngestionChunk.paper_id == paper.id, TNPSCIngestionChunk.page_start == start, TNPSCIngestionChunk.page_end == end))).scalar_one_or_none()
                if chunk is None:
                    chunk = TNPSCIngestionChunk(paper_id=paper.id, page_start=start, page_end=end, status="extracting")
                    session.add(chunk); await session.flush()
            raw = row.get("raw")
            source = row.get("result", row)
            data = ChunkExtractionResult.model_validate_json(raw) if isinstance(raw, str) else ChunkExtractionResult.model_validate(source)
            await persist_extraction(session, paper, chunk, data)


async def status() -> None:
    factory = session_maker()
    async with factory() as session:
        for label, model in (("papers", TNPSCPaper), ("chunks", TNPSCIngestionChunk), ("questions", TNPSCQuestion)):
            rows = (await session.execute(select(func.coalesce(model.ingestion_status if model is TNPSCPaper else model.status if model is TNPSCIngestionChunk else model.key_status, "all"), func.count()).group_by(model.ingestion_status if model is TNPSCPaper else model.status if model is TNPSCIngestionChunk else model.key_status))).all()
            print(f"{label}: " + json.dumps({str(key): count for key, count in rows}))
        reviews = (await session.execute(select(func.count()).select_from(TNPSCQuestion).where(TNPSCQuestion.needs_review.is_(True)))).scalar_one()
        print(f"questions_needing_review: {reviews}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("seed"); p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("discover"); p.add_argument("--dry-run", action="store_true"); p.add_argument("--skip-crawl4ai", action="store_true"); p.add_argument("--skip-search", action="store_true")
    p = sub.add_parser("chunk"); p.add_argument("--limit-papers", type=int); p.add_argument("--exam"); p.add_argument("--retry-failed", action="store_true")
    p = sub.add_parser("extract"); p.add_argument("--limit-chunks", type=int); p.add_argument("--dry-run", action="store_true"); p.add_argument("--retry-failed", action="store_true"); p.add_argument("--use-retry-model", action="store_true")
    p = sub.add_parser("import-jsonl"); p.add_argument("path", type=Path)
    sub.add_parser("status")
    p = sub.add_parser("import-exam-json")
    p.add_argument("questions_path", type=Path)
    p.add_argument("source_pages_path", type=Path)
    args = parser.parse_args()
    if args.command == "seed": task = seed(args.dry_run)
    elif args.command == "discover": task = discover(args)
    elif args.command == "chunk": task = chunk(args)
    elif args.command == "extract": task = dry_run_extract(args) if args.dry_run else extract(args)
    elif args.command == "import-jsonl": task = import_jsonl(args.path)
    elif args.command == "import-exam-json": task = import_exam_questions_cli(args.questions_path, args.source_pages_path)
    else: task = status()
    asyncio.run(task)


async def import_exam_questions_cli(questions_path: Path, source_pages_path: Path) -> None:
    count, appearances = await import_exam_questions(questions_path, source_pages_path)
    print(f"Imported {count} new questions and {appearances} paper appearances.")


if __name__ == "__main__":
    main()
