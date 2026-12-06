"""Bilingual (English & Tamil) email templates and SMTP delivery engine."""

from datetime import datetime, timezone
from email.message import EmailMessage
import smtplib
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

EMAIL_TEMPLATES: dict[str, dict[str, str]] = {
    "welcome_verification": {
        "subject_en": "Verify your email — TNPSC AI Academy",
        "subject_ta": "உங்கள் மின்னஞ்சலைச் சரிபார்க்கவும் — TNPSC AI Academy",
        "body_en": (
            "Hello {full_name},\n\n"
            "Welcome to TNPSC AI Academy. Your application reference is {app_ref}.\n"
            "Please verify your email address using this link:\n{action_url}\n\n"
            "Your account is currently awaiting administrator approval.\n"
        ),
        "body_ta": (
            "வணக்கம் {full_name},\n\n"
            "TNPSC AI Academy-க்கு நல்வரவு. உங்கள் விண்ணப்ப எண்: {app_ref}.\n"
            "உங்கள் மின்னஞ்சலைச் சரிபார்க்க கீழ்க்கண்ட இணைப்பைப் பயன்படுத்தவும்:\n{action_url}\n\n"
            "உங்கள் கணக்கு நிர்வாகி ஒப்புதலுக்காகக் காத்திருக்கிறது.\n"
        ),
    },
    "registration_submitted": {
        "subject_en": "Registration Received ({app_ref}) — TNPSC AI Academy",
        "subject_ta": "பதிவு பெறப்பட்டது ({app_ref}) — TNPSC AI Academy",
        "body_en": (
            "Hello {full_name},\n\n"
            "Your registration ({app_ref}) has been submitted successfully and is currently under administrator review.\n"
        ),
        "body_ta": (
            "வணக்கம் {full_name},\n\n"
            "உங்கள் பதிவு ({app_ref}) வெற்றிகரமாக சமர்ப்பிக்கப்பட்டு நிர்வாகி ஆய்வில் உள்ளது.\n"
        ),
    },
    "account_approved": {
        "subject_en": "Account Approved — TNPSC AI Academy",
        "subject_ta": "கணக்கு அங்கீகரிக்கப்பட்டது — TNPSC AI Academy",
        "body_en": (
            "Hello {full_name},\n\n"
            "Your TNPSC AI Academy account ({app_ref}) has been approved.\n"
            "Sign in at {action_url} to access your learning workspace (email verification required).\n"
        ),
        "body_ta": (
            "வணக்கம் {full_name},\n\n"
            "உங்கள் TNPSC AI Academy கணக்கு ({app_ref}) அங்கீகரிக்கப்பட்டது.\n"
            "மின்னஞ்சல் சரிபார்ப்பிற்குப் பிறகு {action_url} வழியாக உள்நுழையவும்.\n"
        ),
    },
    "account_rejected": {
        "subject_en": "Registration Update — TNPSC AI Academy",
        "subject_ta": "பதிவு நிலை அறிவிப்பு — TNPSC AI Academy",
        "body_en": (
            "Hello {full_name},\n\n"
            "Your registration ({app_ref}) could not be approved.\n"
            "Reason: {reason}\n"
            "If you believe this is an error, please contact an administrator.\n"
        ),
        "body_ta": (
            "வணக்கம் {full_name},\n\n"
            "உங்கள் பதிவு ({app_ref}) அங்கீகரிக்கப்படவில்லை.\n"
            "காரணம்: {reason}\n"
            "மேலும் தகவலுக்கு நிர்வாகியைத் தொடர்பு கொள்ளவும்.\n"
        ),
    },
    "account_suspended": {
        "subject_en": "Account Suspended — TNPSC AI Academy",
        "subject_ta": "கணக்கு தற்காலிகமாக நிறுத்தப்பட்டது — TNPSC AI Academy",
        "body_en": (
            "Hello {full_name},\n\n"
            "Your TNPSC AI Academy account has been suspended.\nReason: {reason}\n"
            "All active sessions have been revoked.\n"
        ),
        "body_ta": (
            "வணக்கம் {full_name},\n\n"
            "உங்கள் TNPSC AI Academy கணக்கு தற்காலிகமாக நிறுத்தப்பட்டுள்ளது.\nகாரணம்: {reason}\n"
        ),
    },
    "account_reactivated": {
        "subject_en": "Account Reactivated — TNPSC AI Academy",
        "subject_ta": "கணக்கு மீண்டும் இயக்கப்பட்டது — TNPSC AI Academy",
        "body_en": (
            "Hello {full_name},\n\n"
            "Your TNPSC AI Academy account has been reactivated. You may sign in at {action_url}.\n"
        ),
        "body_ta": (
            "வணக்கம் {full_name},\n\n"
            "உங்கள் TNPSC AI Academy கணக்கு மீண்டும் இயக்கப்பட்டது. {action_url} வழியாக உள்நுழையலாம்.\n"
        ),
    },
    "password_reset": {
        "subject_en": "Password Reset Request — TNPSC AI Academy",
        "subject_ta": "கடவுச்சொல் மீட்டமைப்பு கோரிக்கை — TNPSC AI Academy",
        "body_en": (
            "Hello {full_name},\n\n"
            "We received a password reset request for your account. Use this link within 30 minutes:\n{action_url}\n"
            "If you did not request this, you can safely ignore this message.\n"
        ),
        "body_ta": (
            "வணக்கம் {full_name},\n\n"
            "உங்கள் கடவுச்சொல்லை மீட்டமைக்க 30 நிமிடங்களுக்குள் கீழ்க்கண்ட இணைப்பைப் பயன்படுத்தவும்:\n{action_url}\n"
        ),
    },
    "password_changed": {
        "subject_en": "Password Changed — TNPSC AI Academy",
        "subject_ta": "கடவுச்சொல் மாற்றப்பட்டது — TNPSC AI Academy",
        "body_en": (
            "Hello {full_name},\n\n"
            "Your account password was changed successfully. Other active sessions were signed out.\n"
        ),
        "body_ta": (
            "வணக்கம் {full_name},\n\n"
            "உங்கள் கணக்கு கடவுச்சொல் மாற்றப்பட்டது. பிற சாதனங்களின் அமர்வுகள் வெளியேற்றப்பட்டன.\n"
        ),
    },
    "security_alert": {
        "subject_en": "Security Alert — TNPSC AI Academy",
        "subject_ta": "பாதுகாப்பு எச்சரிக்கை — TNPSC AI Academy",
        "body_en": (
            "Hello {full_name},\n\n"
            "Security notice: {reason}\n"
            "If this activity was not initiated by you, reset your password immediately.\n"
        ),
        "body_ta": (
            "வணக்கம் {full_name},\n\n"
            "பாதுகாப்பு அறிவிப்பு: {reason}\n"
            "இது உங்கள் செயல் இல்லையெனில் உடனடியாக கடவுச்சொல்லை மாற்றவும்.\n"
        ),
    },
}


def render_bilingual_email(
    template_key: str,
    *,
    language: str = "en",
    context: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """Render subject and plain-text bilingual email content."""
    tpl = EMAIL_TEMPLATES.get(template_key, EMAIL_TEMPLATES["security_alert"])
    ctx = {
        "full_name": "Aspirant",
        "app_ref": "-",
        "action_url": "",
        "reason": "-",
        **(context or {}),
    }

    if language == "ta":
        subject = tpl["subject_ta"].format(**ctx)
        body = tpl["body_ta"].format(**ctx)
    elif language == "both":
        subject = f"{tpl['subject_en'].format(**ctx)} / {tpl['subject_ta'].format(**ctx)}"
        body = f"{tpl['body_en'].format(**ctx)}\n---\n{tpl['body_ta'].format(**ctx)}"
    else:
        subject = tpl["subject_en"].format(**ctx)
        body = tpl["body_en"].format(**ctx)
    return subject, body


def send_smtp_email_sync(
    *,
    to_email: str,
    subject: str,
    body_text: str,
) -> tuple[str, str | None, datetime | None]:
    """Send an email via SMTP. Never returns 'sent' unless SMTP accepts the message."""
    settings = get_settings()
    if not settings.is_smtp_configured:
        return "skipped", "SMTP_HOST is not configured", None

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    msg["To"] = to_email
    msg.set_content(body_text)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return "sent", None, datetime.now(timezone.utc)
    except Exception as exc:
        logger.warning(
            "SMTP email delivery failed",
            extra={"extra_fields": {"error": str(exc)}},
        )
        return "failed", str(exc)[:500], None
