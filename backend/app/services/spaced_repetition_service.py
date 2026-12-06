"""Phase 8E: Spaced Repetition Engine, Smart Flashcard Scheduling & Mistake Revision."""

from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.models.adaptive_learning import (
    RecallRating,
    RevisionReviewEvent,
    RevisionSchedule,
    RevisionSession,
    RevisionStatus,
)
from app.models.exam_attempt import StudentMistake
from app.models.student_learning import Flashcard, FlashcardDeck, FlashcardReview

DEFAULT_INTERVALS = [1, 3, 7, 14, 30]


class SpacedRepetitionService:
    """Transparent configurable interval-based spaced repetition & mistake revision engine."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def schedule_resource(
        self,
        *,
        student_id: uuid.UUID,
        resource_type: str,
        resource_id: str,
        title: str,
        topic_id: uuid.UUID | None = None,
        due_immediately: bool = False,
    ) -> RevisionSchedule:
        existing = (
            await self.session.execute(
                select(RevisionSchedule).where(
                    RevisionSchedule.student_id == student_id,
                    RevisionSchedule.resource_type == resource_type,
                    RevisionSchedule.resource_id == resource_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        now = datetime.now(timezone.utc)
        next_due = now if due_immediately else now + timedelta(days=DEFAULT_INTERVALS[0])
        row = RevisionSchedule(
            student_id=student_id,
            resource_type=resource_type,
            resource_id=resource_id,
            topic_id=topic_id,
            title=title[:250],
            current_interval_days=DEFAULT_INTERVALS[0],
            ease_factor=2.5,
            next_review_at=next_due,
            status=RevisionStatus.DUE.value if due_immediately else RevisionStatus.NEW.value,
            algorithm_version="sr_interval_v1",
        )
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return row

    async def get_revision_dashboard(self, *, student_id: uuid.UUID, daily_limit: int = 25) -> dict:
        now = datetime.now(timezone.utc)
        # Sync open mistakes into revision schedules if not yet scheduled
        mistakes = (
            await self.session.execute(
                select(StudentMistake)
                .where(StudentMistake.student_id == student_id, StudentMistake.is_resolved.is_(False))
                .limit(20)
            )
        ).scalars().all()
        for m in mistakes:
            await self.schedule_resource(
                student_id=student_id,
                resource_type="MISTAKE",
                resource_id=str(m.id),
                title=f"Mistake Review ({str(m.question_id)[:8]})",
                due_immediately=True,
            )

        all_schedules = (
            await self.session.execute(
                select(RevisionSchedule)
                .where(RevisionSchedule.student_id == student_id)
                .order_by(RevisionSchedule.next_review_at.asc())
            )
        ).scalars().all()

        due_today = []
        overdue = []
        upcoming = []
        paused = []
        for s in all_schedules:
            if s.status == RevisionStatus.PAUSED.value:
                paused.append(self._serialize(s))
                continue
            item = self._serialize(s)
            next_rev = s.next_review_at if s.next_review_at.tzinfo else s.next_review_at.replace(tzinfo=timezone.utc)
            if next_rev <= now - timedelta(days=1):
                item["computed_status"] = RevisionStatus.OVERDUE.value
                overdue.append(item)
            elif next_rev <= now:
                item["computed_status"] = RevisionStatus.DUE.value
                due_today.append(item)
            else:
                upcoming.append(item)

        prioritized_queue = (overdue + due_today)[:daily_limit]
        backlog_overflow = max(0, (len(overdue) + len(due_today)) - daily_limit)

        decks = (
            await self.session.execute(
                select(FlashcardDeck)
                .where(FlashcardDeck.publication_status == "PUBLISHED")
                .limit(10)
            )
        ).scalars().all()

        return {
            "due_today_count": len(due_today),
            "overdue_count": len(overdue),
            "upcoming_count": len(upcoming),
            "daily_review_limit": daily_limit,
            "backlog_overflow": backlog_overflow,
            "backlog_note": (
                f"{backlog_overflow} additional overdue items deferred to keep daily workload manageable."
                if backlog_overflow > 0
                else None
            ),
            "queue": prioritized_queue,
            "overdue": overdue[:daily_limit],
            "due_today": due_today[:daily_limit],
            "upcoming": upcoming[:20],
            "paused": paused,
            "flashcard_decks": [
                {"id": str(d.id), "title": d.title, "category": d.category} for d in decks
            ],
        }

    async def start_revision_session(self, *, student_id: uuid.UUID, session_type: str = "DAILY_DUE", limit: int = 20) -> dict:
        dash = await self.get_revision_dashboard(student_id=student_id, daily_limit=limit)
        sess = RevisionSession(
            student_id=student_id,
            session_type=session_type,
            total_items=len(dash["queue"]),
            completed_items=0,
            status="ACTIVE",
        )
        self.session.add(sess)
        await self.session.commit()
        await self.session.refresh(sess)
        return {
            "id": str(sess.id),
            "session_type": sess.session_type,
            "total_items": sess.total_items,
            "completed_items": sess.completed_items,
            "status": sess.status,
            "items": dash["queue"],
        }

    async def get_revision_session(self, *, student_id: uuid.UUID, session_id: uuid.UUID) -> dict:
        sess = (
            await self.session.execute(
                select(RevisionSession).where(
                    RevisionSession.id == session_id, RevisionSession.student_id == student_id
                )
            )
        ).scalar_one_or_none()
        if sess is None:
            raise NotFoundError("Revision session not found.")
        return {
            "id": str(sess.id),
            "session_type": sess.session_type,
            "total_items": sess.total_items,
            "completed_items": sess.completed_items,
            "status": sess.status,
            "started_at": sess.started_at.isoformat(),
            "completed_at": sess.completed_at.isoformat() if sess.completed_at else None,
        }

    async def record_review(
        self,
        *,
        student_id: uuid.UUID,
        schedule_id: uuid.UUID,
        recall_rating: str,
        revision_session_id: uuid.UUID | None = None,
        idempotency_key: str | None = None,
    ) -> dict:
        if recall_rating not in {e.value for e in RecallRating}:
            raise ValidationError("recall_rating must be one of AGAIN, HARD, GOOD, EASY.")

        sched = (
            await self.session.execute(
                select(RevisionSchedule).where(
                    RevisionSchedule.id == schedule_id, RevisionSchedule.student_id == student_id
                )
            )
        ).scalar_one_or_none()
        if sched is None:
            raise NotFoundError("Revision schedule not found.")

        if idempotency_key:
            dup = (
                await self.session.execute(
                    select(RevisionReviewEvent).where(
                        RevisionReviewEvent.revision_schedule_id == schedule_id,
                        RevisionReviewEvent.idempotency_key == idempotency_key,
                    )
                )
            ).scalar_one_or_none()
            if dup is not None:
                return {
                    "idempotent_replay": True,
                    "schedule": self._serialize(sched),
                    "event_id": str(dup.id),
                }

        now = datetime.now(timezone.utc)
        prev_interval = sched.current_interval_days
        prev_due = sched.next_review_at

        if recall_rating == RecallRating.AGAIN.value:
            next_interval = DEFAULT_INTERVALS[0]
            sched.lapse_count += 1
            sched.ease_factor = max(1.3, round(sched.ease_factor - 0.2, 2))
            new_status = RevisionStatus.LEARNING.value
        elif recall_rating == RecallRating.HARD.value:
            next_interval = max(1, int(round(prev_interval * 1.2)))
            sched.ease_factor = max(1.3, round(sched.ease_factor - 0.1, 2))
            new_status = RevisionStatus.REVIEWED.value
        elif recall_rating == RecallRating.GOOD.value:
            # Step through configurable defaults or multiply by ease
            higher = [d for d in DEFAULT_INTERVALS if d > prev_interval]
            next_interval = higher[0] if higher else int(round(prev_interval * sched.ease_factor))
            new_status = RevisionStatus.REVIEWED.value
        else:  # EASY
            higher = [d for d in DEFAULT_INTERVALS if d > prev_interval]
            next_interval = higher[1] if len(higher) >= 2 else max(7, int(round(prev_interval * (sched.ease_factor + 0.3))))
            sched.ease_factor = min(3.0, round(sched.ease_factor + 0.15, 2))
            new_status = RevisionStatus.REVIEWED.value

        next_due = now + timedelta(days=next_interval)
        event = RevisionReviewEvent(
            revision_schedule_id=sched.id,
            revision_session_id=revision_session_id,
            student_id=student_id,
            recall_rating=recall_rating,
            previous_interval_days=prev_interval,
            next_interval_days=next_interval,
            previous_due_date=prev_due,
            next_due_date=next_due,
            idempotency_key=idempotency_key,
            reviewed_at=now,
        )
        self.session.add(event)

        sched.current_interval_days = next_interval
        sched.last_reviewed_at = now
        sched.next_review_at = next_due
        sched.review_count += 1
        sched.last_recall_rating = recall_rating
        sched.status = new_status

        if sched.resource_type == "FLASHCARD":
            try:
                fc_id = uuid.UUID(sched.resource_id)
                self.session.add(
                    FlashcardReview(
                        student_id=student_id,
                        flashcard_id=fc_id,
                        review_result=recall_rating,
                    )
                )
            except ValueError:
                pass

        if revision_session_id:
            rs = (
                await self.session.execute(
                    select(RevisionSession).where(
                        RevisionSession.id == revision_session_id, RevisionSession.student_id == student_id
                    )
                )
            ).scalar_one_or_none()
            if rs:
                rs.completed_items += 1
                if rs.completed_items >= rs.total_items:
                    rs.status = "COMPLETED"
                    rs.completed_at = now

        await self.session.commit()
        await self.session.refresh(sched)
        return {
            "idempotent_replay": False,
            "schedule": self._serialize(sched),
            "event_id": str(event.id),
        }

    async def pause_schedule(self, *, student_id: uuid.UUID, schedule_id: uuid.UUID) -> dict:
        sched = (
            await self.session.execute(
                select(RevisionSchedule).where(
                    RevisionSchedule.id == schedule_id, RevisionSchedule.student_id == student_id
                )
            )
        ).scalar_one_or_none()
        if sched is None:
            raise NotFoundError("Revision schedule not found.")
        sched.status = (
            RevisionStatus.DUE.value
            if sched.status == RevisionStatus.PAUSED.value
            else RevisionStatus.PAUSED.value
        )
        await self.session.commit()
        return self._serialize(sched)

    async def get_history(self, *, student_id: uuid.UUID) -> list[dict]:
        rows = (
            await self.session.execute(
                select(RevisionReviewEvent)
                .where(RevisionReviewEvent.student_id == student_id)
                .order_by(RevisionReviewEvent.reviewed_at.desc())
                .limit(100)
            )
        ).scalars().all()
        return [
            {
                "id": str(r.id),
                "revision_schedule_id": str(r.revision_schedule_id),
                "recall_rating": r.recall_rating,
                "previous_interval_days": r.previous_interval_days,
                "next_interval_days": r.next_interval_days,
                "previous_due_date": r.previous_due_date.isoformat(),
                "next_due_date": r.next_due_date.isoformat(),
                "reviewed_at": r.reviewed_at.isoformat(),
            }
            for r in rows
        ]

    @staticmethod
    def _serialize(s: RevisionSchedule) -> dict:
        return {
            "id": str(s.id),
            "resource_type": s.resource_type,
            "resource_id": s.resource_id,
            "topic_id": str(s.topic_id) if s.topic_id else None,
            "title": s.title,
            "current_interval_days": s.current_interval_days,
            "ease_factor": s.ease_factor,
            "last_reviewed_at": s.last_reviewed_at.isoformat() if s.last_reviewed_at else None,
            "next_review_at": s.next_review_at.isoformat(),
            "review_count": s.review_count,
            "lapse_count": s.lapse_count,
            "last_recall_rating": s.last_recall_rating,
            "algorithm_version": s.algorithm_version,
            "status": s.status,
        }
