"""Pluggable Gemini vision extraction for offline worker use only."""

import asyncio
import json
import random
from pathlib import Path
from typing import Protocol

from google import genai
from google.genai import types
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.tnpsc import TNPSCIngestionChunk, TNPSCPaper, TNPSCQuestion, TNPSCQuestionAppearance
from app.tnpsc.normalize import normalized_question, normalized_question_hash, review_reasons
from app.tnpsc.schemas import ChunkExtractionResult


class BaseQuestionExtractor(Protocol):
    async def extract(self, pdf: bytes, *, page_start: int, page_end: int, model: str) -> tuple[ChunkExtractionResult, str]: ...


class GeminiVisionExtractor:
    """Gemini document vision adapter; called only by the local ingestion CLI."""
    async def extract(self, pdf: bytes, *, page_start: int, page_end: int, model: str) -> tuple[ChunkExtractionResult, str]:
        settings = get_settings()
        if not settings.GEMINI_API_KEY.strip():
            raise RuntimeError("GEMINI_API_KEY is not configured")
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        prompt = (f"Extract every TNPSC question in PDF pages {page_start}-{page_end}. Preserve exact English and Tamil wording; never translate, infer, or invent missing text. Separate side-by-side English/Tamil columns into the matching language fields. Read a visually printed/ticked answer only when a clear tick is visible; do not solve questions or guess answers. Mark unreadable values null and add a confidence note. Return JSON matching this schema: " + json.dumps(ChunkExtractionResult.model_json_schema(), ensure_ascii=False))
        wait = 1.0
        for attempt in range(6):
            try:
                response = await asyncio.to_thread(client.models.generate_content, model=model, contents=[prompt, types.Part.from_bytes(data=pdf, mime_type="application/pdf")], config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=ChunkExtractionResult))
                raw = response.text or "{}"
                return ChunkExtractionResult.model_validate_json(raw), raw
            except Exception as exc:
                if "429" not in str(exc) and "RESOURCE_EXHAUSTED" not in str(exc):
                    raise
                if attempt == 5:
                    raise RuntimeError("Gemini quota exhausted; remaining chunks stay pending for resume") from exc
                await asyncio.sleep(wait + random.uniform(0, wait * 0.2))
                wait = min(wait * 2, 32)
        raise RuntimeError("Gemini extraction failed")


class SuryaOcrExtractor:
    """Adapter placeholder for importing separately generated Surya/Kaggle JSONL."""
    async def extract(self, pdf: bytes, *, page_start: int, page_end: int, model: str) -> tuple[ChunkExtractionResult, str]:
        raise NotImplementedError("Generate Surya OCR JSONL externally, then run tnpsc import-jsonl.")


async def persist_extraction(session: AsyncSession, paper: TNPSCPaper, chunk: TNPSCIngestionChunk, payload: ChunkExtractionResult) -> None:
    for raw in payload.questions:
        question = normalized_question(raw)
        reasons = review_reasons(question)
        qhash = normalized_question_hash(question.question.en, question.question.ta, fallback=f"{paper.id}:{chunk.page_start}:{question.q_no}")
        existing = (await session.execute(select(TNPSCQuestion).where(TNPSCQuestion.normalized_hash == qhash))).scalar_one_or_none()
        options = {k: v.model_dump() for k, v in question.options.items()}
        if existing is None:
            slug = f"TNPSC-{paper.exam.replace(' ', '').upper()}-{paper.year or 'UNK'}-{qhash[:10]}"
            existing = TNPSCQuestion(slug=slug, normalized_hash=qhash, question_en=question.question.en, question_ta=question.question.ta, options=options, correct_option=question.ticked_option, subject_unit=question.subject_unit, key_status=paper.key_status, needs_review=bool(reasons), review_reasons=reasons)
            session.add(existing)
            await session.flush()
        else:
            existing.question_en = existing.question_en or question.question.en
            existing.question_ta = existing.question_ta or question.question.ta
            if not existing.options:
                existing.options = options
            if paper.key_status == "final" and existing.key_status == "tentative" and question.ticked_option:
                existing.correct_option = question.ticked_option
                existing.key_status = "final"
            existing.needs_review = existing.needs_review or bool(reasons)
            existing.review_reasons = sorted(set(existing.review_reasons or []) | set(reasons))
        appearance_query = select(TNPSCQuestionAppearance).where(TNPSCQuestionAppearance.paper_id == paper.id, TNPSCQuestionAppearance.q_no == question.q_no if question.q_no is not None else TNPSCQuestionAppearance.q_no.is_(None), TNPSCQuestionAppearance.question_id == existing.id)
        appearance = (await session.execute(appearance_query)).scalar_one_or_none()
        if appearance is None:
            session.add(TNPSCQuestionAppearance(question_id=existing.id, paper_id=paper.id, q_no=question.q_no, paper_section=question.section, answer_in_paper=question.ticked_option))
    chunk.status = "needs_review" if not payload.questions or any(review_reasons(q) for q in payload.questions) else "done"
    chunk.last_error = None
    await session.commit()
