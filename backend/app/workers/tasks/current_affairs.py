"""Current affairs synchronization background tasks."""

from sqlalchemy import select

from app.workers.app import celery_app, run_with_async_session


@celery_app.task(
    bind=True,
    name="tnpsc.current_affairs.sync_all_sources",
    max_retries=1,
    time_limit=300,
)
def sync_current_affairs_sources_task(self) -> dict[str, int]:
    """Scheduled ingestion of active official current affairs RSS/API sources."""
    from app.models.current_affairs import CurrentAffairsSource
    from app.services.current_affairs_service import CurrentAffairsService

    async def _run(session) -> int:
        sources = (
            await session.execute(
                select(CurrentAffairsSource).where(CurrentAffairsSource.is_active.is_(True))
            )
        ).scalars().all()
        svc = CurrentAffairsService(session)
        total = 0
        for s in sources:
            res = await svc.sync_source(source_id=s.id)
            total += int(res.get("imported", 0))
        return total

    imported = run_with_async_session(_run)
    return {"imported_articles": imported}
