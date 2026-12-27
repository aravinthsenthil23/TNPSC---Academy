"""Durable jobs backed by workspace rows and resumed at application start."""

import asyncio
from datetime import timedelta
from math import ceil
from typing import Literal

from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_engine, get_session_factory
from app.paper_tests.api import queue_evaluation, question_rows, storage_root
from app.paper_tests.extraction import extract_batch, merge_bilingual_questions, question_layout_reference, reconcile_page
from app.paper_tests.models import Document, MockTest, Question, ResearchCache, TestResponse, now
from app.paper_tests.research import (
    VERIFICATION_UNAVAILABLE_MESSAGE, VERIFIED_STATUSES, cache_key, local_research, question_query, research, research_batch, unverified_answer,
    verification_cooldown_remaining, verification_synthesis_cooldown_remaining, verification_unavailable, verified_for_options,
)
from app.paper_tests.schemas import Extracted
from app.paper_tests.text_quality import TAMIL, missing_option_labels, question_quality

logger = get_logger(__name__)
WORKER_LOCK = 62153918032
EVALUATION_WORKER_LOCK = 62153918033
WorkerLane = Literal["extraction", "evaluation"]
VERIFICATION_RETRY_DELAYS = (15, 45, 120, 300, 900, 1800)
RECONCILIATION_PAGE_LIMIT = 12


def missing_numbers(by_number: dict[int, Question]) -> list[int]:
    return sorted(set(range(1, max(by_number, default=0) + 1)) - by_number.keys())


def question_rank(text: str, options: list[dict], confidence: float):
    return not missing_option_labels(option["label"] for option in options), question_quality(text, len(options), confidence)


def store_questions(db, document: Document, by_number: dict[int, Question], items: list[Extracted]) -> None:
    for item in items:
        previous = by_number.get(item.question_number)
        if previous is None and len(by_number) >= 300:
            raise ValueError("This paper exceeds the 300-question limit.")
        paired = None
        if (previous is not None and previous.page_number is not None and item.page_number is not None
                and bool(TAMIL.search(previous.question_text)) != bool(TAMIL.search(item.question_text))
                and len(previous.question_text) <= 24000):
            paired = merge_bilingual_questions(Extracted(
                question_number=previous.question_number,
                question_text=previous.question_text,
                page_number=previous.page_number,
                section_title=previous.section_title,
                options=previous.options_json,
                extraction_confidence=previous.extraction_confidence or 0,
            ), item)
            if paired is not None:
                item = paired
        options = [option.model_dump() for option in item.options]
        values = dict(
            section_title=item.section_title, question_text=item.question_text, options_json=options,
            page_number=item.page_number or (previous.page_number if previous else None),
            extraction_confidence=item.extraction_confidence,
            needs_review=item.extraction_confidence < 70 or bool(missing_option_labels(option["label"] for option in options)),
        )
        if previous is None:
            previous = Question(document_id=document.id, question_number=item.question_number, **values)
            by_number[item.question_number] = previous
            db.add(previous)
        elif paired is not None or question_rank(item.question_text, options, item.extraction_confidence) > question_rank(
            previous.question_text, previous.options_json, previous.extraction_confidence or 0
        ):
            for key, value in values.items():
                setattr(previous, key, value)


def reconciliation_plan(by_number: dict[int, Question], total_pages: int) -> dict[int, set[int]]:
    located = sorted((number, item.page_number) for number, item in by_number.items() if item.page_number)
    plan = {}
    # Reserve work for the final pages, even when the extracted sequence has no internal gap.
    for page in range(max(1, total_pages - 1), total_pages + 1):
        plan[page] = set()
    if located:
        plan.setdefault(located[-1][1], set())
    missing = missing_numbers(by_number)
    defective = [number for number, item in by_number.items() if item.needs_review]
    for number in sorted(set(missing) | set(defective), key=lambda value: (value not in missing, value)):
        before = next(((n, page) for n, page in reversed(located) if n < number), None)
        after = next(((n, page) for n, page in located if n > number), None)
        known = by_number.get(number)
        if known and known.page_number:
            pages = [known.page_number]
        elif before and after:
            first, last = sorted((before[1], after[1]))
            estimate = round(before[1] + (after[1] - before[1]) * (number - before[0]) / (after[0] - before[0]))
            pages = [page for page in (estimate, estimate - 1, estimate + 1) if first <= page <= last]
        elif after:
            pages = [after[1], after[1] - 1]
        elif before:
            pages = [before[1], before[1] + 1]
        else:
            pages = [1]
        for page in pages:
            if 1 <= page <= total_pages and (page in plan or len(plan) < RECONCILIATION_PAGE_LIMIT):
                plan.setdefault(page, set()).add(number)
    return plan


async def extract_document(factory, document_id) -> None:
    async with factory() as db:
        document = await db.get(Document, document_id)
        document.extraction_status = "EXTRACTING"
        await db.commit()
        existing = list(await db.scalars(select(Question).where(Question.document_id == document.id)))
        by_number = {item.question_number: item for item in existing}
        for start in range(document.processed_pages + 1, document.total_pages + 1, 4):
            end = min(start + 3, document.total_pages)
            batch, mode = await extract_batch(
                storage_root() / document.storage_path, document.mime_type, max(1, start - 1), end
            )
            store_questions(db, document, by_number, batch)
            document.processed_pages = end
            document.extracted_count = len(by_number)
            document.missing_numbers_json = missing_numbers(by_number)
            document.warnings_json = [
                *document.warnings_json,
                f"Pages {start}–{end} · {mode} · " + (
                    "Tamil detected" if any(
                        any("\u0b80" <= char <= "\u0bff" for char in item.question_text) for item in batch
                    ) else "English or other script"
                ) + ("" if batch else " · No numbered questions detected"),
            ]
            await db.commit()
        original_last = max(by_number, default=0)
        tail = set(range(max(1, document.total_pages - 1), document.total_pages + 1))
        if by_number and by_number[original_last].page_number:
            tail.add(by_number[original_last].page_number)
        initial_count = len(by_number)
        plan = reconciliation_plan(by_number, document.total_pages)
        failed_pages = []
        for page, wanted in plan.items():
            try:
                recovered = await reconcile_page(
                    storage_root() / document.storage_path, document.mime_type, page, wanted,
                    original_last if page in tail else None,
                )
            except (OSError, ValueError, RuntimeError) as exc:
                logger.warning("Could not reconcile page %s (%s)", page, type(exc).__name__)
                failed_pages.append(page)
                continue
            store_questions(db, document, by_number, recovered)
            document.extracted_count = len(by_number)
            document.missing_numbers_json = missing_numbers(by_number)
            await db.commit()
        document.warnings_json = [*document.warnings_json,
            f"Completeness check · {len(plan)} page(s) checked · {len(by_number) - initial_count} additional question(s) recovered"]
        if failed_pages:
            document.warnings_json = [*document.warnings_json, f"Completeness check could not read pages {', '.join(map(str, failed_pages))}"]
        document.extraction_status = "COMPLETED" if by_number else "FAILED"
        if not by_number:
            document.error_message = "No readable multiple-choice questions were found. Upload the question pages with their answer choices."
        await db.commit()


def summarize(test: MockTest, responses: list[TestResponse]) -> None:
    test.evaluated_count = sum(row.verification_status != "PENDING" for row in responses)
    test.score_correct = sum(row.is_correct is True for row in responses)
    test.score_incorrect = sum(row.is_correct is False for row in responses)
    test.score_unanswered = sum(row.selected_option is None for row in responses)
    test.score_unverified = sum(
        row.verification_status in {"UNVERIFIED", "PROVISIONAL_AI"} for row in responses
    )
    scored = test.score_correct + test.score_incorrect
    test.accuracy_percentage = round(test.score_correct * 100 / scored, 2) if scored else 0


async def evaluate_test(factory, test_id) -> None:
    settings = get_settings()
    parallelism = asyncio.Semaphore(settings.MOCK_TEST_VERIFICATION_CONCURRENCY)
    batch_size = settings.MOCK_TEST_VERIFICATION_BATCH_SIZE
    async with factory() as db:
        test = await db.get(MockTest, test_id)
        if test.verification_retry_at is not None:
            test.verification_retry_at = None
            await db.commit()
        document = await db.get(Document, test.document_id)
        source_path = storage_root() / document.storage_path
        rows = await question_rows(db, test_id)
        responses = [response for _, response in rows]
        groups = {}
        items = {}
        for question, response in rows:
            if response.verification_status != "PENDING":
                continue
            context = ""
            if question.page_number is not None and any(
                term in question.question_text.casefold() for term in ("simplify", "solve", "value of")
            ):
                context = await asyncio.to_thread(
                    question_layout_reference, source_path, question.page_number, question.question_number
                )
            key = cache_key(question.question_text, question.options_json, context)
            groups.setdefault(key, []).append(response)
            items[key] = question.question_text, question.options_json, context

        async def save(results: dict[str, dict], *, cache: bool = True):
            if not results:
                return
            for key, original in results.items():
                if key not in items:
                    continue
                stem, options, _ = items[key]
                if original["verification_status"] in VERIFIED_STATUSES and not verified_for_options(original, options):
                    original = unverified_answer(question_query(stem, options))
                if cache and verified_for_options(original, options):
                    await db.merge(ResearchCache(key=key, result=original, created_at=now()))
                for response in groups[key]:
                    result = original
                    if result["verification_status"] == "UNVERIFIED" and response.correct_option is not None:
                        result = dict(
                            result, correct_option=response.correct_option, verification_status="PROVISIONAL_AI",
                            confidence=response.confidence,
                            explanation=result["explanation"] if result.get("verification_unavailable")
                            else response.explanation or result["explanation"],
                            sources=response.sources_json or [],
                        )
                    response.correct_option = result["correct_option"]
                    response.verification_status = "PENDING" if result.get("verification_unavailable") else result["verification_status"]
                    response.confidence = result["confidence"]
                    response.explanation = result["explanation"]
                    response.sources_json = result["sources"]
                    response.search_query = result["search_query"]
                    response.is_correct = (
                        response.selected_option == response.correct_option
                        if response.selected_option is not None and response.verification_status in VERIFIED_STATUSES
                        else None
                    )
            summarize(test, responses)
            await db.commit()

        cached = {}
        if items:
            existing = await db.scalars(select(ResearchCache).where(
                ResearchCache.key.in_(items), ResearchCache.created_at >= now() - timedelta(days=14)
            ))
            cached = {row.key: dict(row.result) for row in existing if verified_for_options(row.result, items[row.key][1])}
            await save(cached, cache=False)

        local = {}
        for key, (stem, options, context) in items.items():
            if key not in cached and (result := local_research(stem, options, context)) is not None:
                local[key] = result
        await save(local)
        pending = {key: item for key, item in items.items() if key not in cached and key not in local}
        large_test = len(pending) >= 4

        async def fallback(key):
            stem, options, context = pending[key]
            async with parallelism:
                try:
                    result = await research(stem, options, source_context=context, fast=True)
                except Exception as exc:
                    logger.info("Question verification unavailable (%s)", type(exc).__name__)
                    result = verification_unavailable(question_query(stem, options))
                return {key: result}

        batch_slots = asyncio.Semaphore(2)

        async def verify_group(keys):
            async with batch_slots:
                try:
                    verified = await research_batch({key: pending[key] for key in keys})
                except Exception as exc:
                    logger.warning("Verification batch failed (%s)", type(exc).__name__)
                    verified = {}
            return keys, verified

        tasks = set()
        batches = set()
        try:
            keys = list(pending)
            if large_test:
                batches = {asyncio.create_task(verify_group(keys[start:start + batch_size]))
                           for start in range(0, len(keys), batch_size)}
                tasks.update(batches)
            else:
                tasks.update(asyncio.create_task(fallback(key)) for key in keys)
            while tasks:
                completed, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in completed:
                    if task in batches:
                        batches.remove(task)
                        batch_keys, verified = task.result()
                        await save(verified)
                        tasks.update(asyncio.create_task(fallback(key)) for key in batch_keys if key not in verified)
                    else:
                        await save(task.result())
                    tasks.remove(task)
                if verification_synthesis_cooldown_remaining() >= 5:
                    break
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        deferred = [response for response in responses if response.verification_status == "PENDING"]
        if deferred and test.verification_retry_count < len(VERIFICATION_RETRY_DELAYS):
            delay = max(VERIFICATION_RETRY_DELAYS[test.verification_retry_count],
                        ceil(verification_cooldown_remaining()))
            test.verification_retry_count += 1
            test.verification_retry_at = now() + timedelta(seconds=delay)
            test.status = "EVALUATING"
            logger.info("Verification retry scheduled in %s seconds for %s unresolved answers", delay, len(deferred))
        elif deferred:
            for response in deferred:
                response.verification_status = "PROVISIONAL_AI" if response.correct_option else "UNVERIFIED"
                response.explanation = VERIFICATION_UNAVAILABLE_MESSAGE
            test.status = "EVALUATION_FAILED"
        else:
            test.status = "EVALUATED"
        summarize(test, responses)
        await db.commit()


async def run_one(factory, lane: WorkerLane | None = None) -> bool:
    queued = None
    document = None
    async with factory() as db:
        if lane != "evaluation":
            document = await db.scalar(select(Document.id).where(Document.extraction_status.in_(["PENDING", "EXTRACTING"]))
                                       .order_by(Document.created_at).limit(1))
        if lane != "extraction" and document is None:
            expired = await db.scalars(
                select(MockTest).where(MockTest.status == "IN_PROGRESS", MockTest.deadline_at <= now()).with_for_update()
            )
            for test in expired:
                queue_evaluation(test)
            await db.flush()
            queued = await db.scalar(select(MockTest.id).where(
                MockTest.status.in_(["SUBMITTED", "EVALUATING"]),
                (MockTest.verification_retry_at.is_(None) | (MockTest.verification_retry_at <= now())),
            )
                                     .order_by(MockTest.submitted_at).limit(1))
        await db.commit()
    if not queued and not document:
        return False
    try:
        if queued:
            await evaluate_test(factory, queued)
        else:
            await extract_document(factory, document)
    except Exception:
        logger.exception("Workspace job failed")
        async with factory() as db:
            if queued:
                test = await db.get(MockTest, queued)
                test.status = "EVALUATION_FAILED"
            else:
                paper = await db.get(Document, document)
                paper.extraction_status = "FAILED"
                paper.error_message = "Extraction failed. Check the paper or try again with a readable copy."
            await db.commit()
    return True


async def worker_lane(lane: WorkerLane, lock_key: int) -> None:
    engine = get_engine()
    factory = get_session_factory()
    while True:
        try:
            async with engine.connect() as connection:
                is_postgres = connection.dialect.name == "postgresql"
                acquired = not is_postgres or await connection.scalar(
                    text("SELECT pg_try_advisory_lock(:key)"), {"key": lock_key}
                )
                await connection.commit()
                if acquired:
                    try:
                        if await run_one(factory, lane):
                            continue
                    finally:
                        if is_postgres:
                            await connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": lock_key})
                            await connection.commit()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Workspace worker could not poll jobs")
        await asyncio.sleep(1)


async def worker_loop() -> None:
    await asyncio.gather(
        worker_lane("extraction", WORKER_LOCK),
        worker_lane("evaluation", EVALUATION_WORKER_LOCK),
    )
