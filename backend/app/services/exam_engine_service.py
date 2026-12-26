"""Server-authoritative Examination Engine, Deterministic Decimal Scoring, Regrading & Reports."""

import asyncio
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import io
import random
import uuid

import pymupdf
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.audit_log import AuditLog
from app.models.exam_attempt import (
    AttemptActivityLog,
    AttemptAnswer,
    AttemptQuestionSnapshot,
    AttemptStatus,
    DescriptiveSubmission,
    ExamAttempt,
    ExaminationRegradingJob,
    ExamResult,
    LeaderboardEntry,
    ResultQuestionBreakdown,
    ResultRevisionHistory,
    ResultSectionBreakdown,
    StudentMistake,
)
from app.models.mock_exam import (
    ResultReleasePolicy,
    TestLifecycleStatus,
    TestSchedule,
    TestTemplate,
    TestVersion,
)
from app.models.question_bank import (
    QuestionBank,
    QuestionStatistic,
    QuestionVersion,
)
from app.models.user import User
from app.services.ai_service import AIService
from app.services.notification_service import NotificationService
from app.services.question_bank_service import sanitize_csv_cell
from app.services.practice_selection import verified_scoring_version

_LEADERBOARD_LOCKS: dict[uuid.UUID, asyncio.Lock] = {}


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class DescriptiveAIFeedbackSchema(BaseModel):
    structure_feedback: str
    relevance_feedback: str
    concept_completeness: str
    missing_points: list[str]
    suggested_marks_note: str


class ExamEngineService:
    """Handles attempt lifecycle, server timing, answer persistence, scoring & reporting."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.ai = AIService(session)

    async def _get_owned_attempt(
        self, attempt_id: uuid.UUID, student_id: uuid.UUID | None = None
    ) -> ExamAttempt:
        stmt = (
            select(ExamAttempt)
            .execution_options(populate_existing=True)
            .options(
                selectinload(ExamAttempt.snapshots),
                selectinload(ExamAttempt.answers),
                selectinload(ExamAttempt.results).selectinload(ExamResult.question_breakdowns),
                selectinload(ExamAttempt.results).selectinload(ExamResult.section_breakdowns),
            )
            .where(ExamAttempt.id == attempt_id)
        )
        att = (await self.session.execute(stmt)).scalar_one_or_none()
        if att is None:
            raise NotFoundError("Examination attempt not found.")
        if student_id is not None and att.student_id != student_id:
            raise ForbiddenError("Cannot access another student's examination attempt.")
        return att

    async def start_or_resume_attempt(
        self, *, test_id: uuid.UUID, student: User
    ) -> ExamAttempt:
        tpl = (
            await self.session.execute(
                select(TestTemplate)
                .options(
                    selectinload(TestTemplate.versions).selectinload(TestVersion.sections),
                    selectinload(TestTemplate.versions).selectinload(TestVersion.test_questions),
                    selectinload(TestTemplate.versions).selectinload(TestVersion.schedules),
                    selectinload(TestTemplate.assignments),
                )
                .where(TestTemplate.id == test_id)
            )
        ).scalar_one_or_none()
        if tpl is None:
            raise NotFoundError("Examination not found.")

        if tpl.status not in (
            TestLifecycleStatus.PUBLISHED.value,
            TestLifecycleStatus.SCHEDULED.value,
            TestLifecycleStatus.ACTIVE.value,
        ):
            raise ForbiddenError("Examination is not currently available for attempts.")

        if tpl.visibility == "CUSTOM_PRIVATE" and tpl.created_by != student.id:
            raise ForbiddenError("You are not authorized to access this private practice test.")
        if tpl.visibility == "SELECTED_STUDENTS" and not any(
            a.student_id == student.id for a in tpl.assignments
        ):
            raise ForbiddenError("You are not assigned to this examination.")

        tv = next(
            (v for v in tpl.versions if v.id == tpl.current_published_version_id),
            None,
        )
        if tv is None:
            raise ConflictError("Examination has no published version.")

        now = datetime.now(timezone.utc)
        active_sched: TestSchedule | None = None
        if tv.schedules:
            sched = tv.schedules[0]
            starts_at = sched.starts_at if sched.starts_at.tzinfo else sched.starts_at.replace(tzinfo=timezone.utc)
            ends_at = sched.ends_at if sched.ends_at.tzinfo else sched.ends_at.replace(tzinfo=timezone.utc)
            if now < starts_at:
                raise ForbiddenError("Scheduled examination has not started yet.")
            if now >= ends_at:
                raise ForbiddenError("Scheduled examination window has closed.")
            ac_cfg = tv.access_configuration or {}
            grace = int(ac_cfg.get("late_entry_grace_minutes", 15))
            if not ac_cfg.get("allow_late_entry", True) and now > starts_at + timedelta(minutes=grace):
                raise ForbiddenError("Late entry window for this scheduled examination has elapsed.")
            active_sched = sched

        # Check existing attempts for this student & immutable test version
        existing = list(
            (
                await self.session.execute(
                    select(ExamAttempt)
                    .where(
                        ExamAttempt.student_id == student.id,
                        ExamAttempt.test_version_id == tv.id,
                    )
                    .order_by(ExamAttempt.attempt_number.desc())
                )
            )
            .scalars()
            .all()
        )

        # Resume active attempt if still within server deadline; auto-submit if expired
        for att in existing:
            if att.status == AttemptStatus.IN_PROGRESS.value:
                exp = att.expires_at if att.expires_at.tzinfo else att.expires_at.replace(tzinfo=timezone.utc)
                if now >= exp:
                    await self.submit_attempt(
                        attempt_id=att.id,
                        student_id=student.id,
                        submission_type="AUTO_TIMEOUT",
                    )
                else:
                    return await self._get_owned_attempt(att.id, student.id)

        max_attempts = int((tv.access_configuration or {}).get("max_attempts", 3))
        if len(existing) >= max_attempts:
            raise ConflictError(f"Maximum attempts ({max_attempts}) reached for this examination.")

        next_num = (existing[0].attempt_number + 1) if existing else 1
        if tpl.test_type == "CUSTOM_PRACTICE":
            version_ids = {item.question_version_id for item in tv.test_questions}
            versions = (await self.session.execute(
                select(QuestionVersion).where(QuestionVersion.id.in_(version_ids)).options(
                    selectinload(QuestionVersion.question),
                    selectinload(QuestionVersion.options),
                    selectinload(QuestionVersion.answer_keys),
                )
            )).scalars().all()
            if not versions or len(versions) != len(version_ids) or any(
                verified_scoring_version(v.question.question_type, v) is None for v in versions
            ):
                raise ConflictError("This practice test needs a question or answer-key review before it can start.")
        expires_at = now + timedelta(minutes=tv.duration_minutes)
        if active_sched is not None:
            sched_end = (
                active_sched.ends_at
                if active_sched.ends_at.tzinfo
                else active_sched.ends_at.replace(tzinfo=timezone.utc)
            )
            if sched_end < expires_at:
                expires_at = sched_end

        att = ExamAttempt(
            student_id=student.id,
            test_version_id=tv.id,
            schedule_id=active_sched.id if active_sched else None,
            attempt_number=next_num,
            status=AttemptStatus.IN_PROGRESS.value,
            started_at=now,
            expires_at=expires_at,
            last_activity_at=now,
        )
        self.session.add(att)
        await self.session.flush()

        # Load QuestionVersions + options for snapshot creation
        tqs = list(tv.test_questions)
        if (tv.access_configuration or {}).get("randomize_questions"):
            random.shuffle(tqs)

        qv_ids = [tq.question_version_id for tq in tqs]
        qvs_by_id = {}
        if qv_ids:
            qvs = (
                await self.session.execute(
                    select(QuestionVersion)
                    .options(selectinload(QuestionVersion.options), selectinload(QuestionVersion.question))
                    .where(QuestionVersion.id.in_(qv_ids))
                )
            ).scalars().all()
            qvs_by_id = {qv.id: qv for qv in qvs}

        rand_opts = bool((tv.access_configuration or {}).get("randomize_options"))
        for idx, tq in enumerate(tqs, start=1):
            qv = qvs_by_id.get(tq.question_version_id)
            opt_labels = [o.option_label for o in qv.options] if qv else []
            has_sensitive = any(o.is_order_sensitive for o in qv.options) if qv else False
            if rand_opts and not has_sensitive and len(opt_labels) > 1:
                random.shuffle(opt_labels)
            self.session.add(
                AttemptQuestionSnapshot(
                    attempt_id=att.id,
                    test_question_id=tq.id,
                    section_id=tq.section_id,
                    question_version_id=tq.question_version_id,
                    display_order=idx,
                    option_order=opt_labels,
                    scoring_snapshot={
                        "marks": str(tq.marks),
                        "negative_marks": str(tq.negative_marks),
                        "question_type": qv.question.question_type if qv and qv.question else "SINGLE_MCQ",
                        "is_mandatory": tq.is_mandatory,
                    },
                )
            )

        self.session.add(
            AttemptActivityLog(
                attempt_id=att.id,
                event_type="SESSION_STARTED",
                event_metadata={"attempt_number": next_num},
                is_integrity_signal=False,
            )
        )
        await self.session.commit()
        return await self._get_owned_attempt(att.id, student.id)

    async def get_attempt_timer(self, *, attempt_id: uuid.UUID, student_id: uuid.UUID) -> dict:
        att = await self._get_owned_attempt(attempt_id, student_id)
        now = datetime.now(timezone.utc)
        exp = att.expires_at if att.expires_at.tzinfo else att.expires_at.replace(tzinfo=timezone.utc)
        rem = max(0, int((exp - now).total_seconds()))
        if att.status == AttemptStatus.IN_PROGRESS.value and rem == 0:
            await self.submit_attempt(
                attempt_id=att.id, student_id=student_id, submission_type="AUTO_TIMEOUT"
            )
            att = await self._get_owned_attempt(attempt_id, student_id)
        return {
            "attempt_id": str(att.id),
            "status": att.status,
            "server_time": now.isoformat(),
            "started_at": att.started_at.isoformat(),
            "expires_at": exp.isoformat(),
            "remaining_seconds": rem,
        }

    async def get_attempt_questions(self, *, attempt_id: uuid.UUID, student_id: uuid.UUID) -> dict:
        att = await self._get_owned_attempt(attempt_id, student_id)
        tv = (
            await self.session.execute(
                select(TestVersion)
                .options(selectinload(TestVersion.sections), selectinload(TestVersion.test))
                .where(TestVersion.id == att.test_version_id)
            )
        ).scalar_one()
        qv_ids = [s.question_version_id for s in att.snapshots]
        qvs = {}
        if qv_ids:
            rows = (
                await self.session.execute(
                    select(QuestionVersion)
                    .options(selectinload(QuestionVersion.options), selectinload(QuestionVersion.question))
                    .where(QuestionVersion.id.in_(qv_ids))
                )
            ).scalars().all()
            qvs = {r.id: r for r in rows}

        ans_by_snap = {a.attempt_question_id: a for a in att.answers}
        questions_out = []
        for snap in att.snapshots:
            qv = qvs.get(snap.question_version_id)
            if qv is None:
                continue
            opts_by_lbl = {o.option_label: o for o in qv.options}
            ordered_labels = snap.option_order or [o.option_label for o in qv.options]
            ans = ans_by_snap.get(snap.id)
            # NEVER return accepted_answers or explanation during active attempt
            questions_out.append(
                {
                    "attempt_question_id": str(snap.id),
                    "section_id": str(snap.section_id) if snap.section_id else None,
                    "display_order": snap.display_order,
                    "question_type": snap.scoring_snapshot.get("question_type", "SINGLE_MCQ"),
                    "marks": float(snap.scoring_snapshot.get("marks", "1.50")),
                    "negative_marks": float(snap.scoring_snapshot.get("negative_marks", "0.00")),
                    "question_text_en": qv.question_text_en,
                    "question_text_ta": qv.question_text_ta,
                    "media_urls": qv.media_urls,
                    "table_data": qv.table_data,
                    "options": [
                        {
                            "option_label": lbl,
                            "option_text_en": opts_by_lbl[lbl].option_text_en,
                            "option_text_ta": opts_by_lbl[lbl].option_text_ta,
                        }
                        for lbl in ordered_labels
                        if lbl in opts_by_lbl
                    ],
                    "saved_response": ans.response_data if ans else None,
                    "is_marked_for_review": ans.is_marked_for_review if ans else False,
                    "is_visited": ans.is_visited if ans else False,
                    "response_version": ans.response_version if ans else 0,
                }
            )

        now = datetime.now(timezone.utc)
        exp = att.expires_at if att.expires_at.tzinfo else att.expires_at.replace(tzinfo=timezone.utc)
        return {
            "attempt_id": str(att.id),
            "test_id": str(tv.test_id),
            "test_title_en": tv.test.title_en if tv.test else "Mock Test",
            "test_title_ta": tv.test.title_ta if tv.test else None,
            "status": att.status,
            "remaining_seconds": max(0, int((exp - now).total_seconds())),
            "expires_at": exp.isoformat(),
            "access_configuration": tv.access_configuration,
            "sections": [
                {
                    "id": str(sec.id),
                    "section_name_en": sec.section_name_en,
                    "section_name_ta": sec.section_name_ta,
                    "section_order": sec.section_order,
                    "question_count": sec.question_count,
                }
                for sec in tv.sections
            ],
            "questions": questions_out,
        }

    async def save_answer(
        self,
        *,
        attempt_id: uuid.UUID,
        attempt_question_id: uuid.UUID,
        student_id: uuid.UUID,
        response_data: dict | None,
        is_marked_for_review: bool | None,
        response_version: int,
        time_spent_delta: int = 0,
    ) -> AttemptAnswer:
        att = await self._get_owned_attempt(attempt_id, student_id)
        if att.status != AttemptStatus.IN_PROGRESS.value:
            raise ConflictError("Examination attempt is no longer active.")

        now = datetime.now(timezone.utc)
        exp = att.expires_at if att.expires_at.tzinfo else att.expires_at.replace(tzinfo=timezone.utc)
        if now > exp:
            await self.submit_attempt(
                attempt_id=att.id, student_id=student_id, submission_type="AUTO_TIMEOUT"
            )
            raise ConflictError("Examination deadline expired; attempt has been auto-submitted.")

        snap = next((s for s in att.snapshots if s.id == attempt_question_id), None)
        if snap is None:
            raise NotFoundError("Question snapshot does not belong to this attempt.")

        ans = next((a for a in att.answers if a.attempt_question_id == attempt_question_id), None)
        if ans is not None:
            if response_version < ans.response_version:
                # Reject stale out-of-order request without overwriting newer saved state
                raise ConflictError("Stale response version ignored; newer answer already saved.")
            if response_data is not None:
                ans.response_data = response_data
            if is_marked_for_review is not None:
                ans.is_marked_for_review = is_marked_for_review
            ans.is_visited = True
            ans.response_version = max(ans.response_version + 1, response_version + 1)
            ans.time_spent_seconds += max(0, time_spent_delta)
            ans.saved_at = now
        else:
            ans = AttemptAnswer(
                attempt_id=att.id,
                attempt_question_id=attempt_question_id,
                response_data=response_data,
                is_marked_for_review=bool(is_marked_for_review),
                is_visited=True,
                response_version=max(1, response_version),
                time_spent_seconds=max(0, time_spent_delta),
                saved_at=now,
            )
            self.session.add(ans)

        # Persist descriptive submission container if descriptive text/attachment present
        if snap.scoring_snapshot.get("question_type") == "DESCRIPTIVE" and response_data:
            await self.session.flush()
            desc = (
                await self.session.execute(
                    select(DescriptiveSubmission).where(
                        DescriptiveSubmission.attempt_answer_id == ans.id
                    )
                )
            ).scalar_one_or_none()
            if desc is None:
                self.session.add(
                    DescriptiveSubmission(
                        attempt_answer_id=ans.id,
                        answer_text=response_data.get("descriptive_text"),
                        attachment_reference=response_data.get("attachment_path"),
                        evaluation_status="PENDING",
                    )
                )
            else:
                desc.answer_text = response_data.get("descriptive_text")
                desc.attachment_reference = response_data.get("attachment_path")

        att.last_activity_at = now
        await self.session.flush()
        await self.session.commit()
        return ans

    async def log_activity(
        self,
        *,
        attempt_id: uuid.UUID,
        student_id: uuid.UUID,
        event_type: str,
        event_metadata: dict | None,
    ) -> None:
        att = await self._get_owned_attempt(attempt_id, student_id)
        integrity_types = {"TAB_HIDDEN", "FULLSCREEN_EXIT", "COPY_ATTEMPT", "MULTIPLE_SESSION"}
        self.session.add(
            AttemptActivityLog(
                attempt_id=att.id,
                event_type=event_type,
                event_metadata=event_metadata,
                is_integrity_signal=event_type in integrity_types,
            )
        )
        await self.session.commit()

    async def submit_attempt(
        self,
        *,
        attempt_id: uuid.UUID,
        student_id: uuid.UUID,
        submission_type: str = "VOLUNTARY",
    ) -> ExamResult:
        att = await self._get_owned_attempt(attempt_id, student_id)
        # Idempotent submission check
        if att.status in (
            AttemptStatus.SUBMITTED.value,
            AttemptStatus.AUTO_SUBMITTED.value,
            AttemptStatus.EVALUATED.value,
            AttemptStatus.AWAITING_MANUAL_EVALUATION.value,
        ):
            latest = next((r for r in att.results if r.is_latest), None)
            if latest is not None:
                return latest

        now = datetime.now(timezone.utc)
        att.submitted_at = now
        att.submission_type = submission_type
        att.status = (
            AttemptStatus.AUTO_SUBMITTED.value
            if submission_type == "AUTO_TIMEOUT"
            else AttemptStatus.SUBMITTED.value
        )
        self.session.add(
            AttemptActivityLog(
                attempt_id=att.id,
                event_type="AUTO_SUBMITTED" if submission_type == "AUTO_TIMEOUT" else "SUBMITTED",
                is_integrity_signal=False,
            )
        )
        await self.session.commit()
        return await self.evaluate_attempt(attempt_id=att.id)

    async def evaluate_attempt(
        self, *, attempt_id: uuid.UUID, revision_reason: str | None = None, actor_id: uuid.UUID | None = None
    ) -> ExamResult:
        """Deterministic Decimal scoring engine independent of Gemini."""
        att = await self._get_owned_attempt(attempt_id)
        tv = (
            await self.session.execute(
                select(TestVersion)
                .options(selectinload(TestVersion.sections), selectinload(TestVersion.test))
                .where(TestVersion.id == att.test_version_id)
            )
        ).scalar_one()

        qv_ids = [s.question_version_id for s in att.snapshots]
        qvs = {}
        if qv_ids:
            rows = (
                await self.session.execute(
                    select(QuestionVersion)
                    .options(selectinload(QuestionVersion.answer_keys), selectinload(QuestionVersion.question))
                    .where(QuestionVersion.id.in_(qv_ids))
                )
            ).scalars().all()
            qvs = {r.id: r for r in rows}

        ans_by_snap = {a.attempt_question_id: a for a in att.answers}
        sc_cfg = tv.scoring_configuration or {}
        partial_enabled = bool(sc_cfg.get("partial_credit_enabled", False))
        qualifying_marks = Decimal(str(sc_cfg.get("qualifying_marks", 0)))

        previous_latest = next((r for r in att.results if r.is_latest), None)
        next_ver = (previous_latest.result_version + 1) if previous_latest else 1
        if previous_latest is not None:
            previous_latest.is_latest = False

        now = datetime.now(timezone.utc)
        release_policy = tv.result_release_policy
        published_at = now if release_policy == ResultReleasePolicy.IMMEDIATE.value else None

        total_marks = Decimal("0.00")
        maximum_marks = Decimal("0.00")
        correct_count = 0
        incorrect_count = 0
        unanswered_count = 0
        awaiting_manual = False

        sec_totals: dict[uuid.UUID, dict] = {
            sec.id: {"awarded": Decimal("0.00"), "max": Decimal("0.00"), "correct": 0, "attempted": 0}
            for sec in tv.sections
        }

        res = ExamResult(
            attempt_id=att.id,
            result_version=next_ver,
            is_latest=True,
            published_at=published_at,
        )
        self.session.add(res)
        await self.session.flush()

        for snap in att.snapshots:
            qv = qvs.get(snap.question_version_id)
            q_marks = Decimal(str(snap.scoring_snapshot.get("marks", "1.50")))
            q_neg = Decimal(str(snap.scoring_snapshot.get("negative_marks", "0.00")))
            q_type = snap.scoring_snapshot.get("question_type", "SINGLE_MCQ")
            maximum_marks += q_marks

            if snap.section_id and snap.section_id in sec_totals:
                sec_totals[snap.section_id]["max"] += q_marks

            ans = ans_by_snap.get(snap.id)
            resp_data = ans.response_data if ans else None
            ak = qv.answer_keys[0] if qv and qv.answer_keys else None
            accepted = [str(x).strip().upper() for x in (ak.accepted_answers if ak else [])]
            is_cancelled = bool(ak.is_cancelled) if ak else False

            eval_status = "UNANSWERED"
            awarded = Decimal("0.00")

            if is_cancelled:
                eval_status = "CANCELLED"
                awarded = q_marks
            elif q_type == "DESCRIPTIVE":
                desc = None
                if ans is not None:
                    desc = (
                        await self.session.execute(
                            select(DescriptiveSubmission).where(
                                DescriptiveSubmission.attempt_answer_id == ans.id
                            )
                        )
                    ).scalar_one_or_none()
                if desc is not None and desc.evaluation_status == "EVALUATED" and desc.marks_awarded is not None:
                    eval_status = "CORRECT" if desc.marks_awarded > 0 else "INCORRECT"
                    awarded = _q2(desc.marks_awarded)
                    if awarded > 0:
                        correct_count += 1
                    else:
                        incorrect_count += 1
                elif resp_data and (resp_data.get("descriptive_text") or resp_data.get("attachment_path")):
                    eval_status = "PENDING_MANUAL"
                    awaiting_manual = True
                else:
                    eval_status = "UNANSWERED"
                    unanswered_count += 1
            elif q_type == "NUMERICAL":
                num_val = str((resp_data or {}).get("numerical_value", "")).strip()
                if not num_val:
                    eval_status = "UNANSWERED"
                    unanswered_count += 1
                elif num_val.upper() in accepted:
                    eval_status = "CORRECT"
                    awarded = q_marks
                    correct_count += 1
                else:
                    eval_status = "INCORRECT"
                    awarded = -q_neg
                    incorrect_count += 1
            else:
                selected = [
                    str(x).strip().upper()
                    for x in ((resp_data or {}).get("selected_options") or [])
                    if str(x).strip()
                ]
                if not selected:
                    eval_status = "UNANSWERED"
                    unanswered_count += 1
                elif q_type == "MULTIPLE_ANSWER" and len(accepted) > 1:
                    sel_set = set(selected)
                    acc_set = set(accepted)
                    if sel_set == acc_set:
                        eval_status = "CORRECT"
                        awarded = q_marks
                        correct_count += 1
                    elif partial_enabled and sel_set.issubset(acc_set) and len(sel_set) > 0:
                        eval_status = "PARTIAL"
                        awarded = _q2(q_marks * Decimal(len(sel_set)) / Decimal(len(acc_set)))
                        correct_count += 1
                    else:
                        eval_status = "INCORRECT"
                        awarded = -q_neg
                        incorrect_count += 1
                else:
                    if len(selected) == 1 and selected[0] in accepted:
                        eval_status = "CORRECT"
                        awarded = q_marks
                        correct_count += 1
                    else:
                        eval_status = "INCORRECT"
                        awarded = -q_neg
                        incorrect_count += 1

            awarded = _q2(awarded)
            total_marks += awarded
            if snap.section_id and snap.section_id in sec_totals:
                sec_totals[snap.section_id]["awarded"] += awarded
                if eval_status in ("CORRECT", "PARTIAL", "INCORRECT"):
                    sec_totals[snap.section_id]["attempted"] += 1
                if eval_status in ("CORRECT", "PARTIAL"):
                    sec_totals[snap.section_id]["correct"] += 1

            self.session.add(
                ResultQuestionBreakdown(
                    result_id=res.id,
                    attempt_question_id=snap.id,
                    response_snapshot=resp_data,
                    answer_key_reference={"accepted_answers": accepted, "is_cancelled": is_cancelled},
                    evaluation_status=eval_status,
                    marks_awarded=awarded,
                    maximum_marks=_q2(q_marks),
                    scoring_details={"negative_marks": str(q_neg), "question_type": q_type},
                )
            )

            # Update QuestionStatistic and StudentMistake cleanly
            if qv and qv.question_id:
                stat = (
                    await self.session.execute(
                        select(QuestionStatistic).where(QuestionStatistic.question_id == qv.question_id)
                    )
                ).scalar_one_or_none()
                if stat is not None and next_ver == 1:
                    stat.attempts_count += 1
                    if eval_status in ("CORRECT", "PARTIAL"):
                        stat.correct_count += 1
                    elif eval_status == "INCORRECT":
                        stat.incorrect_count += 1
                    else:
                        stat.unanswered_count += 1
                if eval_status == "INCORRECT":
                    existing_m = (
                        await self.session.execute(
                            select(StudentMistake).where(
                                StudentMistake.student_id == att.student_id,
                                StudentMistake.question_id == qv.question_id,
                            )
                        )
                    ).scalar_one_or_none()
                    if existing_m is None:
                        self.session.add(
                            StudentMistake(
                                student_id=att.student_id,
                                question_id=qv.question_id,
                                attempt_id=att.id,
                            )
                        )

        total_marks = _q2(total_marks)
        maximum_marks = _q2(maximum_marks)
        percentage = _q2((total_marks / maximum_marks) * Decimal("100")) if maximum_marks > 0 else Decimal("0.00")
        attempted_total = correct_count + incorrect_count
        accuracy = (
            _q2((Decimal(correct_count) / Decimal(attempted_total)) * Decimal("100"))
            if attempted_total > 0
            else Decimal("0.00")
        )

        started = att.started_at if att.started_at.tzinfo else att.started_at.replace(tzinfo=timezone.utc)
        submitted = att.submitted_at or now
        if submitted.tzinfo is None:
            submitted = submitted.replace(tzinfo=timezone.utc)
        time_taken = max(0, int((submitted - started).total_seconds()))

        for sec in tv.sections:
            st = sec_totals.get(sec.id, {"awarded": Decimal("0.00"), "max": Decimal("0.00"), "correct": 0, "attempted": 0})
            sec_acc = (
                _q2((Decimal(st["correct"]) / Decimal(st["attempted"])) * Decimal("100"))
                if st["attempted"] > 0
                else Decimal("0.00")
            )
            sec_qual_req = Decimal(str((sec.evaluation_rules or {}).get("qualifying_marks", 0)))
            sec_qual = (
                "QUALIFIED" if st["awarded"] >= sec_qual_req else "NOT_QUALIFIED"
            ) if sec_qual_req > 0 else "NA"
            self.session.add(
                ResultSectionBreakdown(
                    result_id=res.id,
                    section_id=sec.id,
                    marks_awarded=_q2(st["awarded"]),
                    maximum_marks=_q2(st["max"]),
                    accuracy=sec_acc,
                    qualification_status=sec_qual,
                )
            )

        res.total_marks = total_marks
        res.maximum_marks = maximum_marks
        res.percentage = percentage
        res.correct_count = correct_count
        res.incorrect_count = incorrect_count
        res.unanswered_count = unanswered_count
        res.accuracy = accuracy
        res.time_taken_seconds = time_taken
        res.evaluation_status = (
            AttemptStatus.AWAITING_MANUAL_EVALUATION.value if awaiting_manual else AttemptStatus.EVALUATED.value
        )
        if awaiting_manual:
            res.qualification_status = "PENDING_MANUAL"
        elif qualifying_marks > 0:
            res.qualification_status = "QUALIFIED" if total_marks >= qualifying_marks else "NOT_QUALIFIED"
        else:
            res.qualification_status = "NA"

        att.status = res.evaluation_status

        if previous_latest is not None and revision_reason:
            self.session.add(
                ResultRevisionHistory(
                    attempt_id=att.id,
                    previous_result_id=previous_latest.id,
                    revised_result_id=res.id,
                    revision_reason=revision_reason,
                    approved_by=actor_id,
                )
            )

        await self.session.commit()
        if res.published_at is not None and (tv.access_configuration or {}).get("leaderboard_eligible", True):
            await self._refresh_leaderboard(tv.id)

        await self.session.refresh(res)
        return res

    async def _refresh_leaderboard(self, test_version_id: uuid.UUID) -> None:
        lock = _LEADERBOARD_LOCKS.setdefault(test_version_id, asyncio.Lock())
        async with lock:
            rows = (
                await self.session.execute(
                    select(ExamResult, ExamAttempt)
                    .join(ExamAttempt, ExamResult.attempt_id == ExamAttempt.id)
                    .where(
                        ExamAttempt.test_version_id == test_version_id,
                        ExamResult.is_latest.is_(True),
                        ExamResult.published_at.is_not(None),
                        ExamAttempt.status != AttemptStatus.INVALIDATED.value,
                    )
                    .order_by(
                        ExamResult.total_marks.desc(),
                        ExamResult.accuracy.desc(),
                        ExamResult.time_taken_seconds.asc(),
                    )
                )
            ).all()

            best_by_student: dict[uuid.UUID, tuple[ExamResult, ExamAttempt]] = {}
            for r, a in rows:
                if a.student_id not in best_by_student:
                    best_by_student[a.student_id] = (r, a)

            ordered = sorted(
                best_by_student.values(),
                key=lambda pair: (-pair[0].total_marks, -pair[0].accuracy, pair[0].time_taken_seconds),
            )
            existing_rows = (
                await self.session.execute(
                    select(LeaderboardEntry).where(
                        LeaderboardEntry.test_version_id == test_version_id
                    )
                )
            ).scalars().all()
            existing_by_student = {e.student_id: e for e in existing_rows}

            for rank_i, (r, a) in enumerate(ordered, start=1):
                entry = existing_by_student.get(a.student_id)
                if entry is None:
                    self.session.add(
                        LeaderboardEntry(
                            test_version_id=test_version_id,
                            student_id=a.student_id,
                            attempt_id=a.id,
                            result_id=r.id,
                            rank_position=rank_i,
                            total_marks=r.total_marks,
                            accuracy=r.accuracy,
                            time_taken_seconds=r.time_taken_seconds,
                        )
                    )
                else:
                    entry.attempt_id = a.id
                    entry.result_id = r.id
                    entry.rank_position = rank_i
                    entry.total_marks = r.total_marks
                    entry.accuracy = r.accuracy
                    entry.time_taken_seconds = r.time_taken_seconds
            await self.session.commit()

    async def publish_result(self, *, result_id: uuid.UUID, actor_id: uuid.UUID) -> ExamResult:
        res = (
            await self.session.execute(
                select(ExamResult)
                .options(selectinload(ExamResult.attempt))
                .where(ExamResult.id == result_id)
            )
        ).scalar_one_or_none()
        if res is None:
            raise NotFoundError("Examination result not found.")
        res.published_at = datetime.now(timezone.utc)
        student = (
            await self.session.execute(select(User).where(User.id == res.attempt.student_id))
        ).scalar_one_or_none()
        if student is not None:
            await NotificationService(self.session).notify_user(
                user=student,
                notification_type="EXAM_RESULT_PUBLISHED",
                title_en="Examination Result Published",
                title_ta="தேர்வு முடிவு வெளியிடப்பட்டது",
                body_en=f"Your score ({res.total_marks}/{res.maximum_marks}) is now available.",
                body_ta=f"உங்கள் மதிப்பெண் ({res.total_marks}/{res.maximum_marks}) வெளியிடப்பட்டுள்ளது.",
                send_email=False,
            )
        await self.session.commit()
        await self._refresh_leaderboard(res.attempt.test_version_id)
        return res

    async def manual_evaluate_descriptive(
        self,
        *,
        result_id: uuid.UUID,
        attempt_answer_id: uuid.UUID,
        marks_awarded: Decimal,
        comments: str | None,
        generate_ai_feedback: bool,
        actor_id: uuid.UUID,
    ) -> ExamResult:
        res = (
            await self.session.execute(
                select(ExamResult)
                .options(selectinload(ExamResult.attempt))
                .where(ExamResult.id == result_id)
            )
        ).scalar_one_or_none()
        if res is None:
            raise NotFoundError("Result not found.")
        desc = (
            await self.session.execute(
                select(DescriptiveSubmission).where(
                    DescriptiveSubmission.attempt_answer_id == attempt_answer_id
                )
            )
        ).scalar_one_or_none()
        if desc is None:
            raise NotFoundError("Descriptive submission not found.")

        desc.marks_awarded = _q2(marks_awarded)
        desc.evaluator_comments = comments
        desc.evaluated_by = actor_id
        desc.evaluation_status = "EVALUATED"
        desc.evaluated_at = datetime.now(timezone.utc)

        if generate_ai_feedback and self.settings.is_gemini_configured and desc.answer_text:
            try:
                fb = await self.ai.generate_structured(
                    untrusted_document_text=desc.answer_text,
                    task_instruction=(
                        "Provide concise formative feedback on this student's descriptive TNPSC answer "
                        "(structure, relevance, completeness, missing points). Do NOT assign an official grade."
                    ),
                    response_schema=DescriptiveAIFeedbackSchema,
                    operation_type="DESCRIPTIVE_FORMATIVE_FEEDBACK",
                )
                desc.ai_feedback = {**fb.model_dump(), "is_formative_ai_feedback": True}
            except Exception:
                pass

        await self.session.commit()
        return await self.evaluate_attempt(
            attempt_id=res.attempt_id,
            revision_reason="Manual descriptive evaluation completed",
            actor_id=actor_id,
        )

    async def regrade_test_version(
        self, *, test_id: uuid.UUID, reason: str, actor_id: uuid.UUID
    ) -> ExaminationRegradingJob:
        tpl = (
            await self.session.execute(
                select(TestTemplate).where(TestTemplate.id == test_id)
            )
        ).scalar_one_or_none()
        if tpl is None or not tpl.current_published_version_id:
            raise NotFoundError("Published examination version not found.")

        attempts = list(
            (
                await self.session.execute(
                    select(ExamAttempt).where(
                        ExamAttempt.test_version_id == tpl.current_published_version_id,
                        ExamAttempt.status.in_(
                            [
                                AttemptStatus.SUBMITTED.value,
                                AttemptStatus.AUTO_SUBMITTED.value,
                                AttemptStatus.EVALUATED.value,
                                AttemptStatus.AWAITING_MANUAL_EVALUATION.value,
                            ]
                        ),
                    )
                )
            )
            .scalars()
            .all()
        )

        job = ExaminationRegradingJob(
            test_version_id=tpl.current_published_version_id,
            created_by=actor_id,
            reason=reason,
            affected_attempts_count=len(attempts),
            status="RUNNING",
        )
        self.session.add(job)
        await self.session.flush()

        regraded = 0
        notif = NotificationService(self.session)
        for att in attempts:
            await self.evaluate_attempt(
                attempt_id=att.id, revision_reason=reason, actor_id=actor_id
            )
            student = (
                await self.session.execute(select(User).where(User.id == att.student_id))
            ).scalar_one_or_none()
            if student is not None:
                await notif.notify_user(
                    user=student,
                    notification_type="EXAM_RESULT_CORRECTED",
                    title_en=f"Revised Result: {tpl.title_en}",
                    title_ta=f"திருத்தப்பட்ட தேர்வு முடிவு: {tpl.title_ta or tpl.title_en}",
                    body_en=f"Your examination result was re-evaluated: {reason}",
                    body_ta=f"தேர்வு முடிவு மறுமதிப்பீடு செய்யப்பட்டது: {reason}",
                    send_email=False,
                )
            regraded += 1

        job.regraded_count = regraded
        job.status = "COMPLETED"
        job.completed_at = datetime.now(timezone.utc)
        job.summary = {"regraded_attempts": regraded}
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="EXAMINATION_REGRADED",
                resource_type="test_template",
                resource_id=str(tpl.id),
                sanitized_metadata={"regraded": regraded, "reason": reason},
            )
        )
        await self.session.commit()
        await self.session.refresh(job)
        return job

    async def export_result_pdf(self, *, result_id: uuid.UUID, student_id: uuid.UUID | None) -> bytes:
        res = (
            await self.session.execute(
                select(ExamResult)
                .options(selectinload(ExamResult.attempt))
                .where(ExamResult.id == result_id)
            )
        ).scalar_one_or_none()
        if res is None:
            raise NotFoundError("Result not found.")
        if student_id is not None and res.attempt.student_id != student_id:
            raise ForbiddenError("Cannot export another student's result.")
        if student_id is not None and res.published_at is None:
            raise ForbiddenError("Result has not been published yet.")

        doc = pymupdf.open()
        page = doc.new_page()
        lines = [
            "TNPSC AI Academy — Examination Score Report",
            f"Result ID: {res.id} | Result Version: v{res.result_version}",
            f"Attempt ID: {res.attempt_id}",
            f"Generated (UTC): {datetime.now(timezone.utc).isoformat()}",
            "------------------------------------------------------------",
            f"Marks Obtained: {res.total_marks} / {res.maximum_marks}",
            f"Percentage: {res.percentage}% | Accuracy: {res.accuracy}%",
            f"Correct: {res.correct_count} | Incorrect: {res.incorrect_count} | Unanswered: {res.unanswered_count}",
            f"Qualification Status: {res.qualification_status}",
            f"Time Taken: {res.time_taken_seconds} seconds",
        ]
        y = 72
        for line in lines:
            page.insert_text((56, y), line, fontsize=11)
            y += 22
        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes

    async def export_results_csv(self) -> str:
        rows = (
            await self.session.execute(
                select(ExamResult, ExamAttempt, User, TestVersion, TestTemplate)
                .join(ExamAttempt, ExamResult.attempt_id == ExamAttempt.id)
                .join(User, ExamAttempt.student_id == User.id)
                .join(TestVersion, ExamAttempt.test_version_id == TestVersion.id)
                .join(TestTemplate, TestVersion.test_id == TestTemplate.id)
                .where(ExamResult.is_latest.is_(True))
                .order_by(ExamResult.created_at.desc())
                .limit(1000)
            )
        ).all()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "result_id",
                "student_ref",
                "student_name",
                "test_title",
                "test_version",
                "result_version",
                "total_marks",
                "maximum_marks",
                "percentage",
                "accuracy",
                "qualification_status",
            ]
        )
        for r, _a, u, tv, tpl in rows:
            writer.writerow(
                [
                    sanitize_csv_cell(r.id),
                    sanitize_csv_cell(u.application_reference),
                    sanitize_csv_cell(u.full_name),
                    sanitize_csv_cell(tpl.title_en),
                    sanitize_csv_cell(tv.version_number),
                    sanitize_csv_cell(r.result_version),
                    sanitize_csv_cell(r.total_marks),
                    sanitize_csv_cell(r.maximum_marks),
                    sanitize_csv_cell(r.percentage),
                    sanitize_csv_cell(r.accuracy),
                    sanitize_csv_cell(r.qualification_status),
                ]
            )
        return buf.getvalue()

    async def get_admin_dashboard(self) -> dict:
        total_tests = int((await self.session.execute(select(func.count(TestTemplate.id)))).scalar_one())
        pub_tests = int(
            (
                await self.session.execute(
                    select(func.count(TestTemplate.id)).where(
                        TestTemplate.status.in_(["PUBLISHED", "SCHEDULED", "ACTIVE"])
                    )
                )
            ).scalar_one()
        )
        sched_tests = int(
            (
                await self.session.execute(
                    select(func.count(TestTemplate.id)).where(TestTemplate.status == "SCHEDULED")
                )
            ).scalar_one()
        )
        total_qs = int((await self.session.execute(select(func.count(QuestionBank.id)))).scalar_one())
        pub_qs = int(
            (
                await self.session.execute(
                    select(func.count(QuestionBank.id)).where(
                        QuestionBank.publication_status == "PUBLISHED"
                    )
                )
            ).scalar_one()
        )
        pending_qs = int(
            (
                await self.session.execute(
                    select(func.count(QuestionBank.id)).where(
                        QuestionBank.publication_status.in_(["DRAFT", "UNDER_REVIEW"])
                    )
                )
            ).scalar_one()
        )
        total_attempts = int((await self.session.execute(select(func.count(ExamAttempt.id)))).scalar_one())
        active_attempts = int(
            (
                await self.session.execute(
                    select(func.count(ExamAttempt.id)).where(
                        ExamAttempt.status == AttemptStatus.IN_PROGRESS.value
                    )
                )
            ).scalar_one()
        )
        completed_attempts = int(
            (
                await self.session.execute(
                    select(func.count(ExamAttempt.id)).where(
                        ExamAttempt.status.in_(
                            [
                                AttemptStatus.SUBMITTED.value,
                                AttemptStatus.AUTO_SUBMITTED.value,
                                AttemptStatus.EVALUATED.value,
                            ]
                        )
                    )
                )
            ).scalar_one()
        )
        pending_manual = int(
            (
                await self.session.execute(
                    select(func.count(DescriptiveSubmission.id)).where(
                        DescriptiveSubmission.evaluation_status == "PENDING"
                    )
                )
            ).scalar_one()
        )
        avg_pct_raw = (
            await self.session.execute(
                select(func.avg(ExamResult.percentage)).where(ExamResult.is_latest.is_(True))
            )
        ).scalar_one()

        # Chart aggregations
        by_type_rows = (
            await self.session.execute(
                select(QuestionBank.question_type, func.count(QuestionBank.id)).group_by(
                    QuestionBank.question_type
                )
            )
        ).all()
        by_diff_rows = (
            await self.session.execute(
                select(QuestionBank.difficulty_level, func.count(QuestionBank.id)).group_by(
                    QuestionBank.difficulty_level
                )
            )
        ).all()
        test_status_rows = (
            await self.session.execute(
                select(TestTemplate.status, func.count(TestTemplate.id)).group_by(
                    TestTemplate.status
                )
            )
        ).all()

        return {
            "kpis": {
                "total_examinations": total_tests,
                "published_examinations": pub_tests,
                "scheduled_examinations": sched_tests,
                "total_questions": total_qs,
                "verified_published_questions": pub_qs,
                "questions_pending_review": pending_qs,
                "total_attempts": total_attempts,
                "active_attempts": active_attempts,
                "completed_attempts": completed_attempts,
                "pending_manual_evaluations": pending_manual,
                "average_percentage": round(float(avg_pct_raw or 0.0), 2),
            },
            "charts": {
                "questions_by_type": [{"name": k, "value": int(v)} for k, v in by_type_rows],
                "questions_by_difficulty": [{"name": k, "value": int(v)} for k, v in by_diff_rows],
                "tests_by_status": [{"name": k, "value": int(v)} for k, v in test_status_rows],
            },
        }
