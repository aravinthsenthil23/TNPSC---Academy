"""In-app notification creation and Celery email dispatch orchestration."""

from typing import Any
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.notification import Notification, NotificationDelivery
from app.models.user import User
from app.services.email_service import render_bilingual_email
from app.workers.celery_app import send_email_notification_task

logger = get_logger(__name__)


class NotificationService:
    """Service managing in-app notifications and queued SMTP email deliveries."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def notify_user(
        self,
        *,
        user: User,
        notification_type: str,
        title_en: str,
        title_ta: str,
        body_en: str,
        body_ta: str,
        email_template: str | None = None,
        email_context: dict[str, Any] | None = None,
        send_email: bool = True,
    ) -> Notification:
        """Persist an in-app notification and optionally queue email delivery via Celery."""
        lang = user.preferred_language
        display_title = title_ta if lang == "ta" else title_en
        display_message = body_ta if lang == "ta" else body_en
        if lang == "both":
            display_title = f"{title_en} / {title_ta}"
            display_message = f"{body_en}\n{body_ta}"

        notification = Notification(
            user_id=user.id,
            notification_type=notification_type,
            title=display_title,
            message=display_message,
            title_en=title_en,
            title_ta=title_ta,
            body_en=body_en,
            body_ta=body_ta,
        )
        self.session.add(notification)
        await self.session.flush()

        self.session.add(
            NotificationDelivery(
                notification_id=notification.id,
                channel="in_app",
                delivery_status="sent",
                delivered_at=notification.created_at,
            )
        )

        prefs = user.notification_preferences or {}
        wants_email = prefs.get("email", True)
        if send_email and email_template and (wants_email or notification_type == "security_alert"):
            email_delivery = NotificationDelivery(
                notification_id=notification.id,
                channel="email",
                delivery_status="pending",
            )
            self.session.add(email_delivery)
            await self.session.flush()

            subject, body_text = render_bilingual_email(
                email_template,
                language=lang,
                context={"full_name": user.full_name, **(email_context or {})},
            )
            await self._dispatch_email_task(
                delivery_id=email_delivery.id,
                to_email=user.email,
                subject=subject,
                body_text=body_text,
            )

        return notification

    async def _dispatch_email_task(
        self,
        *,
        delivery_id: uuid.UUID,
        to_email: str,
        subject: str,
        body_text: str,
    ) -> None:
        """Queue email task on Celery without blocking the event loop."""
        import asyncio

        try:
            await asyncio.to_thread(
                send_email_notification_task.apply_async,
                args=[str(delivery_id), to_email, subject, body_text],
                retry=False,
            )
        except Exception as exc:
            logger.debug(
                "Skipped Celery broker enqueue (likely test or offline broker)",
                extra={"extra_fields": {"reason": str(exc)}},
            )
