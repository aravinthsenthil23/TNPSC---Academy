"""Controlled Phase 5 initial Question Bank & Mock Examination inspection runner.

Respects all Phase 5 integrity rules:
- Never fabricates official previous year question papers.
- Never marks a test as an official pattern simulation unless verified questions match.
- Syncs any existing verified Phase 4 PYQ papers into the centralized QuestionBank cleanly.
"""

import asyncio
import json

from sqlalchemy import func, select

from app.core.seed import ensure_rbac_and_examinations
from app.db.session import get_session_factory
from app.models.mock_exam import TestTemplate
from app.models.pyq import PreviousYearPaper
from app.models.question_bank import QuestionBank
from app.models.syllabus import ExamCategory, Subject
from app.services.question_bank_service import QuestionBankService


async def main() -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        await ensure_rbac_and_examinations(session)
        await session.commit()

        published_pyqs = list(
            (
                await session.execute(
                    select(PreviousYearPaper).where(PreviousYearPaper.publication_status == "PUBLISHED")
                )
            )
            .scalars()
            .all()
        )
        qb_svc = QuestionBankService(session)
        synced_from_pyq = 0
        for p in published_pyqs:
            linked = await qb_svc.sync_pyq_to_question_bank(paper_id=p.id, actor_id=None)
            synced_from_pyq += len(linked)

        total_questions = int((await session.execute(select(func.count(QuestionBank.id)))).scalar_one())
        published_questions = int(
            (
                await session.execute(
                    select(func.count(QuestionBank.id)).where(
                        QuestionBank.publication_status == "PUBLISHED"
                    )
                )
            ).scalar_one()
        )
        total_tests = int((await session.execute(select(func.count(TestTemplate.id)))).scalar_one())
        subjects_count = int((await session.execute(select(func.count(Subject.id)))).scalar_one())
        exams_count = int((await session.execute(select(func.count(ExamCategory.id)))).scalar_one())

        shortage_notes = []
        if published_questions < 50:
            shortage_notes.append(
                f"Only {published_questions} verified published question(s) exist in QuestionBank; "
                "official full-length TNPSC simulations require administrator CSV/XLSX import, PYQ extraction, or reviewed AI generation."
            )

        print(
            json.dumps(
                {
                    "exam_categories_count": exams_count,
                    "subjects_count": subjects_count,
                    "published_pyq_papers_found": len(published_pyqs),
                    "synced_from_pyq": synced_from_pyq,
                    "question_bank_total": total_questions,
                    "question_bank_published": published_questions,
                    "mock_tests_total": total_tests,
                    "shortage_notes": shortage_notes,
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
