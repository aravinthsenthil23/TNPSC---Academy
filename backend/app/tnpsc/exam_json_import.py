"""Import an OCR exam-question JSON export into the canonical TNPSC tables."""

import json
import hashlib
import re
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.session import get_engine
from app.models.tnpsc import TNPSCPaper, TNPSCQuestion, TNPSCQuestionAppearance
from app.tnpsc.normalize import normalize_text


def _load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig") as source:
        return json.load(source)


def _question_and_options(record: dict) -> tuple[str, dict[str, dict[str, str | None]], bool]:
    """Recover clearly labelled options accidentally included in the OCR question text."""
    options = {
        str(option.get("label", "")).strip().upper(): {
            "en": normalize_text(option.get("text")),
            "ta": None,
        }
        for option in record.get("options", [])
        if isinstance(option, dict) and option.get("label")
    }
    lines = str(record.get("question") or "").splitlines()
    complete_prompt_line = next(
        (index for index, line in enumerate(lines) if line.rstrip().endswith(("?", "؟"))),
        None,
    )
    kept_lines: list[str] = []
    recovered = False
    for line_index, line in enumerate(lines):
        # Only recover a missing A-E label on a later line. This avoids treating a
        # question beginning with a standalone letter as an answer option.
        match = re.match(r"^\s*\(?([A-E])\)?(?:[.)]\s*|\s+)(\S.+?)\s*$", line, re.IGNORECASE)
        label = match.group(1).upper() if match else ""
        if line_index > 0 and match and label not in options and len(options) >= 2:
            options[label] = {"en": normalize_text(match.group(2)), "ta": None}
            recovered = True
        elif complete_prompt_line is not None and line_index > complete_prompt_line:
            # Some OCR records append translations, answer choices, and page artifacts
            # to the question field after a complete question sentence. Keep those in
            # raw_import_data for editors, but never present them as question wording.
            continue
        else:
            kept_lines.append(line)
    return normalize_text("\n".join(kept_lines)), options, recovered


async def import_exam_questions(questions_path: Path, source_pages_path: Path) -> tuple[int, int]:
    """Import question records and their matching OCR page text, idempotently."""
    dataset = _load_json(questions_path)
    page_data = _load_json(source_pages_path)
    page_text = {
        (row.get("source_file"), row.get("pdf_page")): row.get("ocr_text")
        for row in page_data.get("pages", [])
    }
    papers = {row["source_file"]: row for row in dataset.get("papers", [])}
    records = dataset.get("questions", [])
    if not records:
        raise ValueError("The question file contains no question records.")

    factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    new_questions = 0
    new_appearances = 0
    async with factory() as session:
        paper_by_file: dict[str, TNPSCPaper] = {}
        for filename, paper_info in papers.items():
            source_id = quote(filename, safe="")
            canonical_url = f"urn:tnpsc-import:user-supplied:{source_id}"
            paper = (
                await session.execute(
                    select(TNPSCPaper).where(TNPSCPaper.canonical_url == canonical_url)
                )
            ).scalar_one_or_none()
            if paper is None:
                year = paper_info.get("year")
                subject = paper_info.get("subject") or "Unknown subject"
                paper = TNPSCPaper(
                    canonical_url=canonical_url,
                    exam="Group IV",
                    year=year,
                    paper_name=f"TNPSC Group IV {year or ''} - {subject} (OCR import)".strip(),
                    key_status="tentative",
                    source_type="user_supplied_ocr",
                    license_attribution="User-supplied OCR; source rights not verified",
                    page_count=None,
                    ingestion_status="completed",
                )
                session.add(paper)
                await session.flush()
            paper_by_file[filename] = paper

        for record in records:
            filename = record.get("source_file")
            paper = paper_by_file.get(filename)
            if paper is None:
                raise ValueError(f"No paper metadata for source file: {filename!r}")

            number = record.get("number")
            text, options, recovered_inline_option = _question_and_options(record)
            q_no = int(number) if number is not None else None
            appearance = (
                await session.execute(
                    select(TNPSCQuestionAppearance).where(
                        TNPSCQuestionAppearance.paper_id == paper.id,
                        TNPSCQuestionAppearance.q_no == q_no
                        if q_no is not None
                        else TNPSCQuestionAppearance.q_no.is_(None),
                    )
                )
            ).scalar_one_or_none()
            # Keep every printed question number independently; OCR text normalization can
            # collapse distinct numerical/matching questions that share the same wording.
            digest_source = json.dumps(
                {"source": filename, "number": number, "page": record.get("page"),
                 "question": text, "options": options},
                ensure_ascii=False, sort_keys=True,
            )
            digest = hashlib.sha256(digest_source.encode("utf-8")).hexdigest()
            source_page = page_text.get((filename, record.get("page")))
            raw_metadata = {"record": record, "page_ocr_text": source_page}
            reasons = ["imported_ocr_requires_review"]
            if recovered_inline_option:
                reasons.append("option_recovered_from_question_text_requires_review")
            if record.get("review_required"):
                reasons.append("source_record_requires_review")
            status = record.get("option_extraction_status")
            if status:
                reasons.append(f"option_extraction_{status}")
            for note in record.get("notes", []):
                reasons.append(f"source_note: {note}")

            # Re-importing the same paper/question repairs its existing OCR row in place
            # while keeping it unreviewed. The printed paper position is the stable key.
            existing_at_position = (
                await session.get(TNPSCQuestion, appearance.question_id)
                if appearance is not None
                else None
            )
            if existing_at_position is not None:
                question = existing_at_position
            else:
                question = (
                    await session.execute(
                        select(TNPSCQuestion).where(TNPSCQuestion.normalized_hash == digest)
                    )
                ).scalar_one_or_none()

            if question is None:
                question = TNPSCQuestion(
                    slug=f"TNPSC-IMPORT-{paper.year or 'UNK'}-{digest[:16]}",
                    normalized_hash=digest,
                    question_en=text,
                    options=options,
                    raw_import_data=raw_metadata,
                    correct_option=None,
                    subject_unit=papers[filename].get("subject"),
                    key_status="tentative",
                    needs_review=True,
                    review_reasons=reasons,
                )
                session.add(question)
                await session.flush()
                new_questions += 1
            else:
                if question.needs_review:
                    question.normalized_hash = digest
                    question.question_en = text
                    question.options = options
                    question.raw_import_data = raw_metadata
                    question.needs_review = True
                    question.review_reasons = sorted(set(reasons))

            if appearance is None:
                session.add(
                    TNPSCQuestionAppearance(
                        question_id=question.id,
                        paper_id=paper.id,
                        q_no=q_no,
                        paper_section=f"PDF page {record.get('page')}"
                        if record.get("page") is not None
                        else None,
                        answer_in_paper=None,
                    )
                )
                new_appearances += 1

        await session.commit()
    return new_questions, new_appearances
