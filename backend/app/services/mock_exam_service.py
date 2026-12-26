"""Service layer for Enterprise Mock Examination Builder, Pattern Validation, Scheduling & Discovery."""

from datetime import datetime, timezone
from decimal import Decimal
import random
import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError, ValidationError
from app.models.audit_log import AuditLog
from app.models.exam_attempt import AttemptStatus, ExamAttempt
from app.models.mock_exam import (
    ResultReleasePolicy,
    TestAssignment,
    TestLifecycleStatus,
    TestQuestion,
    TestSchedule,
    TestSection,
    TestTemplate,
    TestType,
    TestVersion,
)
from app.models.question_bank import QuestionBank, QuestionVersion
from app.models.user import User
from app.services.html_sanitizer import sanitize_rich_html
from app.services.notification_service import NotificationService
from app.services.question_bank_service import QuestionBankService
from app.services.practice_selection import eligible_version, select_previous_year_questions


class MockExamService:
    """Handles test creation, section/question assembly, validation, publication, and discovery."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_hydrated_test(self, test_id: uuid.UUID) -> TestTemplate:
        stmt = (
            select(TestTemplate)
            .execution_options(populate_existing=True)
            .options(
                selectinload(TestTemplate.versions).selectinload(TestVersion.sections),
                selectinload(TestTemplate.versions).selectinload(TestVersion.test_questions),
                selectinload(TestTemplate.versions).selectinload(TestVersion.schedules),
                selectinload(TestTemplate.assignments),
            )
            .where(TestTemplate.id == test_id)
        )
        test = (await self.session.execute(stmt)).scalar_one_or_none()
        if test is None:
            raise NotFoundError("Examination template not found.")
        return test

    async def create_test(
        self,
        *,
        title_en: str,
        title_ta: str | None,
        description: str | None,
        exam_category_id: uuid.UUID | None,
        syllabus_version_id: uuid.UUID | None,
        exam_stage_id: uuid.UUID | None,
        subject_id: uuid.UUID | None,
        test_type: str,
        difficulty_level: str,
        visibility: str,
        is_official_pattern_simulation: bool,
        duration_minutes: int,
        instructions_en: str | None,
        instructions_ta: str | None,
        scoring_configuration: dict | None,
        access_configuration: dict | None,
        result_release_policy: str,
        sections: list[dict],
        question_ids: list[uuid.UUID],
        auto_select_count: int = 0,
        topic_ids: list[uuid.UUID] | None = None,
        actor_id: uuid.UUID,
    ) -> TestTemplate:
        if duration_minutes <= 0:
            raise ValidationError("Examination duration must be greater than zero minutes.")

        tpl = TestTemplate(
            title_en=title_en.strip(),
            title_ta=title_ta.strip() if title_ta else None,
            description=description,
            exam_category_id=exam_category_id,
            syllabus_version_id=syllabus_version_id,
            exam_stage_id=exam_stage_id,
            subject_id=subject_id,
            test_type=test_type,
            difficulty_level=difficulty_level,
            visibility=visibility,
            is_official_pattern_simulation=is_official_pattern_simulation,
            status=TestLifecycleStatus.DRAFT.value,
            created_by=actor_id,
        )
        self.session.add(tpl)
        await self.session.flush()

        sc_cfg = scoring_configuration or {
            "default_marks": 1.5,
            "negative_marking_enabled": False,
            "negative_marks_per_wrong": 0.0,
            "qualifying_marks": 0.0,
            "partial_credit_enabled": False,
            "rounding_decimals": 2,
        }
        ac_cfg = access_configuration or {
            "max_attempts": 3,
            "allow_late_entry": True,
            "late_entry_grace_minutes": 15,
            "randomize_questions": False,
            "randomize_options": False,
            "fullscreen_recommended": True,
            "tab_switch_tracking": True,
            "block_ai_copilot": True,
            "leaderboard_eligible": True,
        }

        tv = TestVersion(
            test_id=tpl.id,
            version_number=1,
            duration_minutes=duration_minutes,
            instructions_en=sanitize_rich_html(instructions_en),
            instructions_ta=sanitize_rich_html(instructions_ta),
            scoring_configuration=sc_cfg,
            access_configuration=ac_cfg,
            result_release_policy=result_release_policy or ResultReleasePolicy.IMMEDIATE.value,
        )
        self.session.add(tv)
        await self.session.flush()

        # Gather selected published question versions (deduplicated)
        selected_qvs: list[tuple[QuestionBank, QuestionVersion]] = []
        seen_q_ids: set[uuid.UUID] = set()
        if question_ids:
            q_stmt = (
                select(QuestionBank)
                .options(selectinload(QuestionBank.versions).selectinload(QuestionVersion.answer_keys))
                .where(QuestionBank.id.in_(question_ids))
            )
            by_id = {q.id: q for q in (await self.session.execute(q_stmt)).scalars().all()}
            for qid in question_ids:
                if qid in seen_q_ids or qid not in by_id:
                    continue
                qb = by_id[qid]
                pub_v = next(
                    (v for v in qb.versions if v.id == qb.current_published_version_id),
                    qb.versions[0] if qb.versions else None,
                )
                if pub_v is not None:
                    selected_qvs.append((qb, pub_v))
                    seen_q_ids.add(qid)

        if auto_select_count > 0:
            auto_stmt = (
                select(QuestionBank)
                .options(selectinload(QuestionBank.versions).selectinload(QuestionVersion.answer_keys))
                .where(QuestionBank.publication_status == "PUBLISHED")
            )
            if exam_category_id:
                auto_stmt = auto_stmt.where(
                    or_(
                        QuestionBank.exam_category_id == exam_category_id,
                        QuestionBank.exam_category_id.is_(None),
                    )
                )
            if subject_id:
                auto_stmt = auto_stmt.where(QuestionBank.subject_id == subject_id)
            if topic_ids:
                auto_stmt = auto_stmt.where(QuestionBank.topic_id.in_(topic_ids))
            pool = [
                q
                for q in (await self.session.execute(auto_stmt)).scalars().all()
                if q.id not in seen_q_ids
            ]
            random.shuffle(pool)
            for qb in pool[:auto_select_count]:
                pub_v = next(
                    (v for v in qb.versions if v.id == qb.current_published_version_id),
                    None,
                )
                if pub_v is not None:
                    selected_qvs.append((qb, pub_v))
                    seen_q_ids.add(qb.id)

        # Create sections (default single section if none supplied)
        section_objs: list[TestSection] = []
        if not sections:
            sec = TestSection(
                test_version_id=tv.id,
                section_name_en="Section A — General Assessment",
                section_name_ta="பிரிவு அ — பொதுத் தேர்வு",
                section_order=1,
                question_count=len(selected_qvs),
                maximum_marks=Decimal("0.00"),
                duration_minutes=duration_minutes,
            )
            self.session.add(sec)
            await self.session.flush()
            section_objs.append(sec)
        else:
            for idx, sec_in in enumerate(sections, start=1):
                sec = TestSection(
                    test_version_id=tv.id,
                    section_name_en=sec_in["section_name_en"],
                    section_name_ta=sec_in.get("section_name_ta"),
                    section_order=int(sec_in.get("section_order") or idx),
                    question_count=int(sec_in.get("question_count") or 0),
                    maximum_marks=Decimal(str(sec_in.get("maximum_marks") or "0.00")),
                    duration_minutes=sec_in.get("duration_minutes"),
                    evaluation_rules=sec_in.get("evaluation_rules"),
                )
                self.session.add(sec)
                await self.session.flush()
                section_objs.append(sec)

        default_marks = Decimal(str(sc_cfg.get("default_marks", 1.5)))
        neg_marks = (
            Decimal(str(sc_cfg.get("negative_marks_per_wrong", 0)))
            if sc_cfg.get("negative_marking_enabled")
            else Decimal("0.00")
        )

        total_marks = Decimal("0.00")
        sec_idx = 0
        sec_assigned = 0
        for order_i, (qb, qv) in enumerate(selected_qvs, start=1):
            while (
                sec_idx + 1 < len(section_objs)
                and section_objs[sec_idx].question_count > 0
                and sec_assigned >= section_objs[sec_idx].question_count
            ):
                sec_idx += 1
                sec_assigned = 0
            target_sec = section_objs[sec_idx]
            sec_assigned += 1

            q_marks = qv.default_marks if qv.default_marks is not None else default_marks
            q_neg = qv.negative_marks if qv.negative_marks else neg_marks
            ak_id = qv.answer_keys[0].id if qv.answer_keys else None

            self.session.add(
                TestQuestion(
                    test_version_id=tv.id,
                    section_id=target_sec.id,
                    question_version_id=qv.id,
                    answer_key_id=ak_id,
                    question_order=order_i,
                    marks=q_marks,
                    negative_marks=q_neg,
                    is_mandatory=True,
                )
            )
            total_marks += q_marks

        tv.total_questions = len(selected_qvs)
        tv.total_marks = total_marks
        if len(section_objs) == 1:
            section_objs[0].question_count = len(selected_qvs)
            section_objs[0].maximum_marks = total_marks

        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="MOCK_TEST_CREATED",
                resource_type="test_template",
                resource_id=str(tpl.id),
                sanitized_metadata={"test_type": test_type, "total_questions": tv.total_questions},
            )
        )
        await self.session.commit()
        return await self.get_hydrated_test(tpl.id)

    async def create_from_pyq_paper(
        self,
        *,
        paper_id: uuid.UUID,
        duration_minutes: int | None,
        actor_id: uuid.UUID,
    ) -> TestTemplate:
        from app.models.pyq import PreviousYearPaper

        paper = (
            await self.session.execute(
                select(PreviousYearPaper).where(PreviousYearPaper.id == paper_id)
            )
        ).scalar_one_or_none()
        if paper is None:
            raise NotFoundError("Previous year paper not found.")

        qb_svc = QuestionBankService(self.session)
        linked = await qb_svc.sync_pyq_to_question_bank(paper_id=paper_id, actor_id=actor_id)
        if not linked:
            raise ValidationError("Previous year paper has no extracted questions.")

        # Auto-verify & publish synced official PYQ items if they have non-unavailable keys
        for qb in linked:
            latest = qb.versions[0] if qb.versions else None
            if (
                latest
                and qb.publication_status == "DRAFT"
                and latest.answer_keys
                and latest.answer_keys[0].accepted_answers != ["UNAVAILABLE"]
            ):
                qb.publication_status = "PUBLISHED"
                qb.current_published_version_id = latest.id
                latest.verification_status = "VERIFIED"
                latest.published_at = datetime.now(timezone.utc)
        await self.session.commit()

        tpl = await self.create_test(
            title_en=f"{paper.title} (Mock Test)",
            title_ta=paper.title_ta,
            description=f"Official TNPSC PYQ simulation sourced from {paper.title}.",
            exam_category_id=paper.exam_category_id,
            syllabus_version_id=paper.syllabus_version_id,
            exam_stage_id=paper.exam_stage_id,
            subject_id=None,
            test_type=TestType.PREVIOUS_YEAR_PAPER.value,
            difficulty_level="MEDIUM",
            visibility="ALL_APPROVED",
            is_official_pattern_simulation=True,
            duration_minutes=duration_minutes or paper.duration_minutes or 180,
            instructions_en="<p>Answer all questions preserving official TNPSC paper numbering and marking scheme.</p>",
            instructions_ta="<p>அதிகாரப்பூர்வ TNPSC வினாத்தாள் வரிசைப்படி அனைத்து கேள்விகளுக்கும் பதிலளிக்கவும்.</p>",
            scoring_configuration=None,
            access_configuration=None,
            result_release_policy=ResultReleasePolicy.IMMEDIATE.value,
            sections=[],
            question_ids=[q.id for q in linked],
            actor_id=actor_id,
        )
        tpl.source_pyq_paper_id = paper.id
        await self.session.commit()
        return await self.get_hydrated_test(tpl.id)

    async def create_custom_practice(
        self,
        *,
        student_id: uuid.UUID,
        exam_category_id: uuid.UUID | None,
        subject_id: uuid.UUID | None,
        topic_ids: list[uuid.UUID],
        question_count: int,
        difficulty_level: str | None,
        duration_minutes: int,
        previous_year_only: bool = False,
    ) -> TestTemplate:
        stmt = (
            select(QuestionBank)
            .options(
                selectinload(QuestionBank.versions).selectinload(QuestionVersion.answer_keys),
                selectinload(QuestionBank.versions).selectinload(QuestionVersion.options),
            )
            .where(
                QuestionBank.publication_status == "PUBLISHED",
                QuestionBank.question_type != "DESCRIPTIVE",
            )
        )
        if exam_category_id:
            stmt = stmt.where(
                or_(
                    QuestionBank.exam_category_id == exam_category_id,
                    QuestionBank.exam_category_id.is_(None),
                )
            )
        if subject_id:
            stmt = stmt.where(QuestionBank.subject_id == subject_id)
        if topic_ids:
            stmt = stmt.where(QuestionBank.topic_id.in_(topic_ids))
        if difficulty_level:
            stmt = stmt.where(QuestionBank.difficulty_level == difficulty_level)

        if previous_year_only:
            stmt = stmt.where(
                QuestionBank.source_type == "OFFICIAL_PREVIOUS_YEAR",
                QuestionBank.previous_exam_year.is_not(None),
            )
            if exam_category_id:
                stmt = stmt.where(QuestionBank.exam_category_id == exam_category_id)
        pool = [q for q in (await self.session.execute(stmt)).scalars().all() if eligible_version(q)]
        if len(pool) < question_count:
            raise ValidationError(
                f"Only {len(pool)} reviewed questions with verified answers match these filters. "
                "Choose fewer questions or try again after the question bank has been reviewed."
            )
        if previous_year_only:
            chosen = select_previous_year_questions(pool, question_count)
        else:
            random.shuffle(pool)
            chosen = pool[:question_count]

        tpl = await self.create_test(
            title_en=f"{'Previous Year Practice' if previous_year_only else 'Custom Practice'} ({len(chosen)} Questions)",
            title_ta=f"தனிப்பயன் பயிற்சி ({len(chosen)} வினாக்கள்)",
            description="Student-configured practice session using published question bank items.",
            exam_category_id=exam_category_id,
            syllabus_version_id=None,
            exam_stage_id=None,
            subject_id=subject_id,
            test_type=TestType.CUSTOM_PRACTICE.value,
            difficulty_level=difficulty_level or "MEDIUM",
            visibility="CUSTOM_PRIVATE",
            is_official_pattern_simulation=False,
            duration_minutes=max(5, duration_minutes),
            instructions_en="<p>Custom timed practice test. Answers and explanations appear after submission.</p>",
            instructions_ta=None,
            scoring_configuration=None,
            access_configuration={"max_attempts": 1, "randomize_questions": True, "leaderboard_eligible": False},
            result_release_policy=ResultReleasePolicy.IMMEDIATE.value,
            sections=[],
            question_ids=[q.id for q in chosen],
            actor_id=student_id,
        )
        tpl.status = TestLifecycleStatus.PUBLISHED.value
        tv = tpl.versions[0]
        tv.published_by = student_id
        tv.published_at = datetime.now(timezone.utc)
        tpl.current_published_version_id = tv.id
        await self.session.commit()
        return await self.get_hydrated_test(tpl.id)

    async def validate_test_version(self, test_id: uuid.UUID) -> dict:
        tpl = await self.get_hydrated_test(test_id)
        tv = tpl.versions[0] if tpl.versions else None
        if tv is None:
            raise ValidationError("Test has no version.")

        errors: list[str] = []
        warnings: list[str] = []
        if tv.total_questions <= 0 or not tv.test_questions:
            errors.append("Examination must include at least one published question.")
        if tv.duration_minutes <= 0:
            errors.append("Examination duration must be greater than zero.")

        qv_ids = [tq.question_version_id for tq in tv.test_questions]
        unverified_qs = 0
        missing_keys = 0
        if qv_ids:
            qv_rows = (
                await self.session.execute(
                    select(QuestionVersion, QuestionBank)
                    .join(QuestionBank, QuestionVersion.question_id == QuestionBank.id)
                    .options(selectinload(QuestionVersion.answer_keys))
                    .where(QuestionVersion.id.in_(qv_ids))
                )
            ).all()
            for qv, qb in qv_rows:
                if qv.published_at is None and qb.publication_status != "PUBLISHED":
                    unverified_qs += 1
                if qb.question_type != "DESCRIPTIVE" and not qv.answer_keys:
                    missing_keys += 1

        if unverified_qs > 0:
            errors.append(f"{unverified_qs} selected question(s) are not yet PUBLISHED.")
        if missing_keys > 0:
            errors.append(f"{missing_keys} objective question(s) lack an answer key.")

        return {
            "valid": len(errors) == 0,
            "total_questions": tv.total_questions,
            "total_marks": float(tv.total_marks),
            "sections_count": len(tv.sections),
            "errors": errors,
            "warnings": warnings,
        }

    async def publish_test(self, *, test_id: uuid.UUID, actor_id: uuid.UUID) -> TestTemplate:
        report = await self.validate_test_version(test_id)
        if not report["valid"]:
            raise ValidationError("; ".join(report["errors"]))

        tpl = await self.get_hydrated_test(test_id)
        tv = tpl.versions[0]
        tv.published_by = actor_id
        tv.published_at = datetime.now(timezone.utc)
        tpl.current_published_version_id = tv.id
        tpl.status = TestLifecycleStatus.PUBLISHED.value

        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="MOCK_TEST_PUBLISHED",
                resource_type="test_template",
                resource_id=str(tpl.id),
                sanitized_metadata={"version_id": str(tv.id)},
            )
        )
        await self.session.commit()
        return await self.get_hydrated_test(tpl.id)

    async def schedule_test(
        self,
        *,
        test_id: uuid.UUID,
        starts_at: datetime,
        ends_at: datetime,
        result_release_at: datetime | None,
        actor_id: uuid.UUID,
    ) -> TestSchedule:
        if ends_at <= starts_at:
            raise ValidationError("Schedule end time must be after start time.")
        tpl = await self.get_hydrated_test(test_id)
        if not tpl.current_published_version_id:
            await self.publish_test(test_id=test_id, actor_id=actor_id)
            tpl = await self.get_hydrated_test(test_id)

        sched = TestSchedule(
            test_version_id=tpl.current_published_version_id,
            starts_at=starts_at,
            ends_at=ends_at,
            result_release_at=result_release_at,
            status="SCHEDULED",
        )
        self.session.add(sched)
        tpl.status = TestLifecycleStatus.SCHEDULED.value
        await self.session.commit()
        await self.session.refresh(sched)
        return sched

    async def assign_students(
        self, *, test_id: uuid.UUID, student_ids: list[uuid.UUID], actor_id: uuid.UUID
    ) -> int:
        tpl = await self.get_hydrated_test(test_id)
        existing = {a.student_id for a in tpl.assignments}
        added = 0
        notif = NotificationService(self.session)
        for sid in student_ids:
            if sid in existing:
                continue
            self.session.add(TestAssignment(test_id=tpl.id, student_id=sid, assigned_by=actor_id))
            await notif.create_notification(
                user_id=sid,
                notification_type="EXAM_ASSIGNED",
                title_en=f"Examination Assigned: {tpl.title_en}",
                title_ta=f"தேர்வு ஒதுக்கப்பட்டது: {tpl.title_ta or tpl.title_en}",
                body_en=f"You have been assigned to {tpl.title_en}.",
                body_ta=f"உங்களுக்கு {tpl.title_ta or tpl.title_en} தேர்வு ஒதுக்கப்பட்டுள்ளது.",
            )
            added += 1
        await self.session.commit()
        return added

    async def transition_test_status(
        self, *, test_id: uuid.UUID, target_status: str, actor_id: uuid.UUID
    ) -> TestTemplate:
        tpl = await self.get_hydrated_test(test_id)
        allowed = {
            TestLifecycleStatus.CANCELLED.value,
            TestLifecycleStatus.ARCHIVED.value,
            TestLifecycleStatus.CLOSED.value,
            TestLifecycleStatus.ACTIVE.value,
        }
        if target_status not in allowed:
            raise ValidationError(f"Unsupported test transition: {target_status}")
        tpl.status = target_status
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action=f"MOCK_TEST_{target_status}",
                resource_type="test_template",
                resource_id=str(tpl.id),
            )
        )
        await self.session.commit()
        return await self.get_hydrated_test(tpl.id)

    async def list_student_tests(
        self,
        *,
        student: User,
        test_type: str | None = None,
        exam_category_id: uuid.UUID | None = None,
        search: str | None = None,
    ) -> list[dict]:
        stmt = (
            select(TestTemplate)
            .options(
                selectinload(TestTemplate.versions).selectinload(TestVersion.schedules),
                selectinload(TestTemplate.assignments),
            )
            .where(
                TestTemplate.status.in_(
                    [
                        TestLifecycleStatus.PUBLISHED.value,
                        TestLifecycleStatus.SCHEDULED.value,
                        TestLifecycleStatus.ACTIVE.value,
                    ]
                )
            )
            .order_by(TestTemplate.updated_at.desc())
        )
        if test_type:
            stmt = stmt.where(TestTemplate.test_type == test_type)
        if exam_category_id:
            stmt = stmt.where(TestTemplate.exam_category_id == exam_category_id)
        if search:
            stmt = stmt.where(TestTemplate.title_en.ilike(f"%{search.strip()}%"))

        tests = list((await self.session.execute(stmt)).scalars().all())
        results: list[dict] = []
        for tpl in tests:
            if tpl.visibility == "CUSTOM_PRIVATE" and tpl.created_by != student.id:
                continue
            if tpl.visibility == "SELECTED_STUDENTS" and not any(
                a.student_id == student.id for a in tpl.assignments
            ):
                continue

            pub_ver = next(
                (v for v in tpl.versions if v.id == tpl.current_published_version_id),
                None,
            )
            if pub_ver is None:
                continue

            att_rows = list(
                (
                    await self.session.execute(
                        select(ExamAttempt)
                        .options(selectinload(ExamAttempt.results))
                        .where(
                            ExamAttempt.student_id == student.id,
                            ExamAttempt.test_version_id == pub_ver.id,
                        )
                        .order_by(ExamAttempt.attempt_number.desc())
                    )
                )
                .scalars()
                .all()
            )
            active_att = next(
                (a for a in att_rows if a.status == AttemptStatus.IN_PROGRESS.value), None
            )
            latest_res = None
            for a in att_rows:
                r = next((res for res in a.results if res.is_latest and res.published_at), None)
                if r:
                    latest_res = {
                        "result_id": str(r.id),
                        "total_marks": float(r.total_marks),
                        "maximum_marks": float(r.maximum_marks),
                        "percentage": float(r.percentage),
                    }
                    break

            max_attempts = int((pub_ver.access_configuration or {}).get("max_attempts", 3))
            results.append(
                {
                    "id": str(tpl.id),
                    "test_version_id": str(pub_ver.id),
                    "title_en": tpl.title_en,
                    "title_ta": tpl.title_ta,
                    "description": tpl.description,
                    "exam_category_id": str(tpl.exam_category_id) if tpl.exam_category_id else None,
                    "subject_id": str(tpl.subject_id) if tpl.subject_id else None,
                    "test_type": tpl.test_type,
                    "difficulty_level": tpl.difficulty_level,
                    "status": tpl.status,
                    "total_questions": pub_ver.total_questions,
                    "total_marks": float(pub_ver.total_marks),
                    "duration_minutes": pub_ver.duration_minutes,
                    "max_attempts": max_attempts,
                    "attempts_used": len(att_rows),
                    "active_attempt_id": str(active_att.id) if active_att else None,
                    "latest_result": latest_res,
                    "schedules": [
                        {
                            "id": str(s.id),
                            "starts_at": s.starts_at.isoformat(),
                            "ends_at": s.ends_at.isoformat(),
                            "status": s.status,
                        }
                        for s in pub_ver.schedules
                    ],
                }
            )
        return results
