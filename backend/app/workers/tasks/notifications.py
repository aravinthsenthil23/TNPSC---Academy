"""Notification delivery background tasks."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.models.notification import NotificationDelivery
from app.services.email_service import send_smtp_email_sync
from app.workers.app import celery_app


@celery_app.task(
    bind=True,
    name="tnpsc.notifications.send_email",
    max_retries=3,
    default_retry_delay=30,
)
def send_email_notification_task(
    self,
    delivery_id: str,
    to_email: str,
    subject: str,
    body_text: str,
) -> dict[str, str]:
    """Deliver email via SMTP and persist delivery status with retries."""
    settings = get_settings()
    status, error_message, delivered_at = send_smtp_email_sync(
        to_email=to_email,
        subject=subject,
        body_text=body_text,
    )

    engine = create_engine(settings.sync_database_url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine)
    try:
        with SessionLocal() as session:
            delivery = session.execute(
                select(NotificationDelivery).where(
                    NotificationDelivery.id == uuid.UUID(delivery_id)
                )
            ).scalar_one_or_none()
            if delivery is not None:
                delivery.delivery_status = status
                delivery.error_message = error_message
                delivery.delivered_at = delivered_at or (
                    datetime.now(timezone.utc) if status == "sent" else None
                )
                if status == "failed":
                    delivery.retry_count += 1
                session.commit()
    finally:
        engine.dispose()

    if status == "failed" and self.request.retries < self.max_retries:
        raise self.retry(exc=RuntimeError(error_message or "SMTP delivery failure"))

    return {"delivery_id": delivery_id, "status": status}
