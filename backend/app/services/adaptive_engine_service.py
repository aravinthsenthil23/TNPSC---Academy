"""Phase 8B: Knowledge Gap Identification, Learning Priority Engine, Next Best Action & Adaptation."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.adaptive_learning import (
    AdaptiveLearningConfiguration,
    AdaptiveLearningDecision,
    KnowledgeGapType,
    LearningPriorityScore,
    PriorityLevel,
    RevisionSchedule,
    RevisionStatus,
    StudentKnowledgeGap,
    StudentLearningProfile,
)
from app.models.analytics import LearningRecommendation, TopicMastery
from app.models.exam_attempt import StudentMistake
from app.models.learning import MaterialPublicationStatus, StudyMaterial
from app.models.syllabus import Subject, SyllabusVersion, Topic, Unit
from app.services.analytics_service import AnalyticsService

DEFAULT_PRIORITY_WEIGHTS = {
    "knowledge_gap": 25,
    "syllabus_relevance": 20,
    "revision_urgency": 20,
    "exam_deadline_pressure": 15,
    "recurring_mistakes": 10,
    "prerequisite_importance": 10,
}


class AdaptiveEngineService:
    """Deterministic knowledge gap detection, topic priority scoring, next best action & adaptation."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_priority_weights(self) -> dict:
        cfg = (
            await self.session.execute(
                select(AdaptiveLearningConfiguration)
                .where(
                    AdaptiveLearningConfiguration.configuration_type == "PRIORITY_WEIGHTS",
                    AdaptiveLearningConfiguration.is_active.is_(True),
                )
                .order_by(AdaptiveLearningConfiguration.version_number.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if cfg and isinstance(cfg.configuration_values, dict):
            return cfg.configuration_values
        return dict(DEFAULT_PRIORITY_WEIGHTS)

    async def identify_knowledge_gaps(self, *, student_id: uuid.UUID) -> list[dict]:
        """Identify evidence-backed knowledge gaps without marking unassessed topics as weak."""
        analytics = AnalyticsService(self.session)
        mastery_rows = await analytics.get_topic_mastery(student_id=student_id)
        mistakes = await analytics.get_mistake_patterns(student_id=student_id)
        profile = (
            await self.session.execute(
                select(StudentLearningProfile).where(StudentLearningProfile.student_id == student_id)
            )
        ).scalar_one_or_none()
        exam_id = profile.target_exam_id if profile else None

        overdue_topics = set(
            (
                await self.session.execute(
                    select(RevisionSchedule.topic_id).where(
                        RevisionSchedule.student_id == student_id,
                        RevisionSchedule.topic_id.isnot(None),
                        RevisionSchedule.status.in_([RevisionStatus.DUE.value, RevisionStatus.OVERDUE.value]),
                    )
                )
            ).scalars().all()
        )

        # Load topic -> subject mapping
        topic_rows = (
            await self.session.execute(
                select(Topic, Unit.subject_id).join(Unit, Topic.unit_id == Unit.id)
            )
        ).all()
        topic_subject = {t.id: sid for t, sid in topic_rows}
        topic_titles = {t.id: t.title_en for t, _ in topic_rows}

        open_mistake_count = sum(1 for m in mistakes if not m.get("is_resolved"))

        # Refresh open gaps for student deterministically
        await self.session.execute(
            delete(StudentKnowledgeGap).where(
                StudentKnowledgeGap.student_id == student_id,
                StudentKnowledgeGap.resolution_status == "OPEN",
            )
        )

        created_gaps: list[StudentKnowledgeGap] = []
        for tm in mastery_rows:
            tid = uuid.UUID(tm["topic_id"])
            sid = topic_subject.get(tid)
            sample = int(tm.get("evidence_sample_size") or 0)
            status = tm.get("mastery_status")
            acc = float(tm.get("accuracy") or 0.0)

            if sample == 0 or status == "NOT_ASSESSED":
                gap_type = KnowledgeGapType.INSUFFICIENT_EVIDENCE.value
                priority = PriorityLevel.NOT_ASSESSED.value
                intervention = f"Complete a short diagnostic or introductory study session for '{topic_titles.get(tid, 'Topic')}' to gather assessment evidence."
            elif status == "BEGINNER" or (sample < 3 and acc < 50.0):
                gap_type = KnowledgeGapType.FOUNDATIONAL_GAP.value
                priority = PriorityLevel.HIGH.value
                intervention = "Review foundational study notes and attempt easy verified practice questions."
            elif status == "NEEDS_REVISION":
                gap_type = KnowledgeGapType.CONCEPTUAL_GAP.value
                priority = PriorityLevel.CRITICAL.value
                intervention = "Study core concept notes, review mistake explanations, and practice medium-difficulty questions."
            elif tid in overdue_topics:
                gap_type = KnowledgeGapType.REVISION_REQUIRED.value
                priority = PriorityLevel.HIGH.value
                intervention = "Complete overdue spaced-repetition review before attempting new topics."
            elif status == "DEVELOPING":
                gap_type = KnowledgeGapType.PRACTICE_GAP.value
                priority = PriorityLevel.MEDIUM.value
                intervention = "Attempt targeted topic-wise adaptive practice to build consistency."
            else:
                continue

            gap = StudentKnowledgeGap(
                student_id=student_id,
                exam_category_id=exam_id,
                subject_id=sid,
                topic_id=tid,
                gap_type=gap_type,
                supporting_evidence={
                    "mastery_status": status,
                    "accuracy": acc,
                    "sample_size": sample,
                    "open_mistakes_total": open_mistake_count,
                },
                evidence_sample_size=sample,
                last_assessment_at=datetime.fromisoformat(tm["last_assessed_at"]) if tm.get("last_assessed_at") else None,
                recommended_intervention=intervention,
                priority=priority,
                resolution_status="OPEN",
            )
            self.session.add(gap)
            created_gaps.append(gap)

        await self.session.commit()
        return [
            {
                "id": str(g.id),
                "subject_id": str(g.subject_id) if g.subject_id else None,
                "topic_id": str(g.topic_id) if g.topic_id else None,
                "topic_title": topic_titles.get(g.topic_id) if g.topic_id else None,
                "gap_type": g.gap_type,
                "supporting_evidence": g.supporting_evidence,
                "evidence_sample_size": g.evidence_sample_size,
                "recommended_intervention": g.recommended_intervention,
                "priority": g.priority,
                "resolution_status": g.resolution_status,
            }
            for g in created_gaps
        ]

    async def calculate_topic_priorities(self, *, student_id: uuid.UUID) -> list[dict]:
        """Deterministic configurable priority scoring engine (priority_v1)."""
        weights = await self.get_priority_weights()
        profile = (
            await self.session.execute(
                select(StudentLearningProfile).where(StudentLearningProfile.student_id == student_id)
            )
        ).scalar_one_or_none()
        syllabus_version_id = profile.syllabus_version_id if profile else None

        # Deadline pressure (0-100): higher when exam is closer
        deadline_pressure = 30.0
        if profile and profile.target_exam_date:
            days_left = max(1, (profile.target_exam_date - datetime.now(timezone.utc).date()).days)
            deadline_pressure = round(min(100.0, max(20.0, (90.0 / days_left) * 50.0)), 2)

        mastery_rows = (
            await self.session.execute(
                select(TopicMastery).where(TopicMastery.student_id == student_id)
            )
        ).scalars().all()
        mastery_by_topic = {m.topic_id: m for m in mastery_rows}

        overdue_topics = set(
            (
                await self.session.execute(
                    select(RevisionSchedule.topic_id).where(
                        RevisionSchedule.student_id == student_id,
                        RevisionSchedule.topic_id.isnot(None),
                        RevisionSchedule.next_review_at <= datetime.now(timezone.utc),
                        RevisionSchedule.status != RevisionStatus.PAUSED.value,
                    )
                )
            ).scalars().all()
        )

        # Fetch topics across active subjects (and resolve published syllabus version if unset)
        if not syllabus_version_id:
            sv = (
                await self.session.execute(
                    select(SyllabusVersion).where(SyllabusVersion.status == "PUBLISHED").limit(1)
                )
            ).scalar_one_or_none()
            if sv:
                syllabus_version_id = sv.id

        stmt = (
            select(Topic, Unit, Subject)
            .join(Unit, Topic.unit_id == Unit.id)
            .join(Subject, Unit.subject_id == Subject.id)
            .where(Subject.status == "ACTIVE")
        )

        topic_rows = (await self.session.execute(stmt.limit(100))).all()

        await self.session.execute(
            delete(LearningPriorityScore).where(LearningPriorityScore.student_id == student_id)
        )

        results: list[dict] = []
        for topic, unit, subj in topic_rows:
            tm = mastery_by_topic.get(topic.id)
            sample = tm.evidence_sample_size if tm else 0
            if tm is None or sample == 0:
                gap_score = 50.0  # Needs diagnostic evidence, not assumed weak
                p_level_override = PriorityLevel.NOT_ASSESSED.value
            else:
                gap_score = round(max(0.0, 100.0 - float(tm.mastery_score)), 2)
                p_level_override = None

            syl_rel = 80.0  # Base syllabus relevance within active version
            rev_urg = 90.0 if topic.id in overdue_topics else 25.0
            mistake_score = 60.0 if (tm and float(tm.mastery_score) < 55.0 and sample > 0) else 20.0
            prereq_score = 70.0 if getattr(unit, "unit_number", 1) <= 2 else 45.0

            total_score = round(
                (gap_score * weights.get("knowledge_gap", 25) / 100.0)
                + (syl_rel * weights.get("syllabus_relevance", 20) / 100.0)
                + (rev_urg * weights.get("revision_urgency", 20) / 100.0)
                + (deadline_pressure * weights.get("exam_deadline_pressure", 15) / 100.0)
                + (mistake_score * weights.get("recurring_mistakes", 10) / 100.0)
                + (prereq_score * weights.get("prerequisite_importance", 10) / 100.0),
                2,
            )

            if p_level_override and sample == 0:
                p_level = PriorityLevel.NOT_ASSESSED.value
            elif total_score >= 75.0:
                p_level = PriorityLevel.CRITICAL.value
            elif total_score >= 60.0:
                p_level = PriorityLevel.HIGH.value
            elif total_score >= 40.0:
                p_level = PriorityLevel.MEDIUM.value
            else:
                p_level = PriorityLevel.LOW.value

            comp = {
                "knowledge_gap": gap_score,
                "syllabus_relevance": syl_rel,
                "revision_urgency": rev_urg,
                "exam_deadline_pressure": deadline_pressure,
                "recurring_mistakes": mistake_score,
                "prerequisite_importance": prereq_score,
            }
            evidence = {
                "sample_size": sample,
                "mastery_score": float(tm.mastery_score) if tm else None,
                "mastery_status": tm.mastery_status if tm else "NOT_ASSESSED",
                "overdue_revision": topic.id in overdue_topics,
                "weights_used": weights,
            }

            row = LearningPriorityScore(
                student_id=student_id,
                topic_id=topic.id,
                syllabus_version_id=syllabus_version_id,
                priority_score=total_score,
                priority_level=p_level,
                component_scores=comp,
                supporting_evidence=evidence,
                algorithm_version="priority_v1",
            )
            self.session.add(row)
            results.append(
                {
                    "topic_id": str(topic.id),
                    "topic_title": topic.title_en,
                    "subject_id": str(subj.id),
                    "subject_name": subj.name_en,
                    "priority_score": total_score,
                    "priority_level": p_level,
                    "component_scores": comp,
                    "supporting_evidence": evidence,
                    "algorithm_version": "priority_v1",
                }
            )

        await self.session.commit()
        results.sort(key=lambda r: r["priority_score"], reverse=True)
        return results

    async def get_next_best_action(self, *, student_id: uuid.UUID) -> dict:
        """Select the highest-value next learning activity based on revisions, gaps, mistakes, and resources."""
        now = datetime.now(timezone.utc)
        due_rev = (
            await self.session.execute(
                select(RevisionSchedule)
                .where(
                    RevisionSchedule.student_id == student_id,
                    RevisionSchedule.next_review_at <= now,
                    RevisionSchedule.status != RevisionStatus.PAUSED.value,
                )
                .order_by(RevisionSchedule.next_review_at.asc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if due_rev is not None:
            return {
                "recommended_activity": "REVISE_SPACED_REPETITION",
                "title": f"Complete due revision: {due_rev.title}",
                "topic_id": str(due_rev.topic_id) if due_rev.topic_id else None,
                "resource_type": due_rev.resource_type,
                "resource_id": due_rev.resource_id,
                "resource_link": "/dashboard/revision",
                "estimated_duration_minutes": 15,
                "duration_is_estimate": True,
                "priority": PriorityLevel.HIGH.value,
                "reason": "Scheduled spaced-repetition interval has expired; timely recall strengthens retention.",
                "supporting_evidence": {"review_count": due_rev.review_count, "next_review_at": due_rev.next_review_at.isoformat()},
                "expected_learning_objective": "Reinforce recall and prevent forgetting of previously studied concepts.",
            }

        open_mistake = (
            await self.session.execute(
                select(StudentMistake)
                .where(StudentMistake.student_id == student_id, StudentMistake.is_resolved.is_(False))
                .order_by(StudentMistake.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if open_mistake is not None:
            return {
                "recommended_activity": "REVIEW_INCORRECT_ANSWERS",
                "title": "Review unresolved examination mistake and attempt a similar practice item",
                "topic_id": None,
                "resource_type": "MISTAKE",
                "resource_id": str(open_mistake.id),
                "resource_link": "/dashboard/revision",
                "estimated_duration_minutes": 20,
                "duration_is_estimate": True,
                "priority": PriorityLevel.HIGH.value,
                "reason": "Unresolved incorrect examination response detected in your mistake notebook.",
                "supporting_evidence": {"mistake_id": str(open_mistake.id)},
                "expected_learning_objective": "Correct conceptual misunderstanding and verify recovery via practice.",
            }

        priorities = await self.calculate_topic_priorities(student_id=student_id)
        if priorities:
            top = priorities[0]
            tid = uuid.UUID(top["topic_id"])
            mat = (
                await self.session.execute(
                    select(StudyMaterial)
                    .where(
                        StudyMaterial.topic_id == tid,
                        StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value,
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
            if top["priority_level"] == PriorityLevel.NOT_ASSESSED.value:
                return {
                    "recommended_activity": "DIAGNOSTIC_OR_INTRO_STUDY",
                    "title": f"Establish baseline for {top['topic_title']}",
                    "topic_id": top["topic_id"],
                    "subject_id": top["subject_id"],
                    "resource_type": "STUDY_MATERIAL" if mat else "ADAPTIVE_PRACTICE",
                    "resource_id": str(mat.id) if mat else top["topic_id"],
                    "resource_link": f"/dashboard/learning-library/{mat.id}" if mat else "/dashboard/adaptive-practice",
                    "estimated_duration_minutes": 25,
                    "duration_is_estimate": True,
                    "priority": PriorityLevel.MEDIUM.value,
                    "reason": "Topic has no assessment evidence yet; complete introductory study or diagnostic practice.",
                    "supporting_evidence": top["supporting_evidence"],
                    "expected_learning_objective": f"Build initial understanding and diagnostic baseline in {top['topic_title']}.",
                }
            return {
                "recommended_activity": "TARGETED_PRACTICE_AND_STUDY",
                "title": f"Prioritize {top['topic_title']} ({top['subject_name']})",
                "topic_id": top["topic_id"],
                "subject_id": top["subject_id"],
                "resource_type": "STUDY_MATERIAL" if mat else "ADAPTIVE_PRACTICE",
                "resource_id": str(mat.id) if mat else top["topic_id"],
                "resource_link": "/dashboard/adaptive-practice",
                "estimated_duration_minutes": 30,
                "duration_is_estimate": True,
                "priority": top["priority_level"],
                "reason": f"Highest computed priority score ({top['priority_score']}) based on knowledge gap and syllabus relevance.",
                "supporting_evidence": top["supporting_evidence"],
                "expected_learning_objective": f"Improve accuracy and mastery in {top['topic_title']}.",
            }

        return {
            "recommended_activity": "CONFIGURE_LEARNING_PROFILE",
            "title": "Complete your learning profile or attend a diagnostic mock test",
            "topic_id": None,
            "resource_type": None,
            "resource_id": None,
            "resource_link": "/dashboard/my-learning",
            "estimated_duration_minutes": 15,
            "duration_is_estimate": True,
            "priority": PriorityLevel.MEDIUM.value,
            "reason": "No target syllabus topics or assessment evidence found yet.",
            "supporting_evidence": {},
            "expected_learning_objective": "Establish your target TNPSC examination and initial study roadmap.",
        }

    async def record_adaptation_decision(
        self,
        *,
        student_id: uuid.UUID,
        trigger_type: str,
        trigger_reference: str | None,
        decision_type: str,
        previous_configuration: dict | None,
        proposed_configuration: dict | None,
        supporting_evidence: dict | None,
        decision_reason: str,
    ) -> dict:
        row = AdaptiveLearningDecision(
            student_id=student_id,
            trigger_type=trigger_type,
            trigger_reference=trigger_reference,
            decision_type=decision_type,
            previous_configuration=previous_configuration,
            proposed_configuration=proposed_configuration,
            supporting_evidence=supporting_evidence,
            decision_reason=decision_reason,
            algorithm_version="adaptive_v1",
        )
        self.session.add(row)
        await self.session.commit()
        return {
            "id": str(row.id),
            "trigger_type": row.trigger_type,
            "decision_type": row.decision_type,
            "decision_reason": row.decision_reason,
            "algorithm_version": row.algorithm_version,
            "created_at": row.created_at.isoformat(),
        }

    async def list_decision_history(self, *, student_id: uuid.UUID) -> list[dict]:
        rows = (
            await self.session.execute(
                select(AdaptiveLearningDecision)
                .where(AdaptiveLearningDecision.student_id == student_id)
                .order_by(AdaptiveLearningDecision.created_at.desc())
                .limit(50)
            )
        ).scalars().all()
        return [
            {
                "id": str(r.id),
                "trigger_type": r.trigger_type,
                "trigger_reference": r.trigger_reference,
                "decision_type": r.decision_type,
                "previous_configuration": r.previous_configuration,
                "proposed_configuration": r.proposed_configuration,
                "supporting_evidence": r.supporting_evidence,
                "decision_reason": r.decision_reason,
                "algorithm_version": r.algorithm_version,
                "overridden_by_student": r.overridden_by_student,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
