import smtplib
from email.message import EmailMessage
from typing import Optional

from app.config.settings import get_settings

settings = get_settings()


def send_email(to_email: str, subject: str, body: str) -> Optional[str]:
    """Send an email using SMTP settings. Returns error string on failure, None on success."""
    if not settings.smtp_host or not settings.smtp_user:
        # SMTP not configured
        return "SMTP not configured"

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
    except Exception as exc:
        return str(exc)

    return None
