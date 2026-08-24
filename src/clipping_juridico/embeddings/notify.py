from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Sequence

logger = logging.getLogger("clipping_juridico.embeddings.notify")


def _env_or_default(key: str, default: str | None = None) -> str | None:
    value = os.environ.get(key)
    return value if value is not None and value.strip() else default


def send_failure_alert(
    subject: str,
    message: str,
    recipients: Sequence[str],
) -> bool:
    smtp_host = _env_or_default("SMTP_HOST")
    smtp_port = int(_env_or_default("SMTP_PORT", "587") or "587")
    smtp_user = _env_or_default("SMTP_USER")
    smtp_password = _env_or_default("SMTP_PASSWORD")
    sender = _env_or_default("SMTP_FROM", smtp_user or "clipping@local")

    if not smtp_host or not recipients:
        return False

    email_message = EmailMessage()
    email_message["Subject"] = subject
    email_message["From"] = sender
    email_message["To"] = ", ".join(recipients)
    email_message.set_content(message)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            if smtp_user and smtp_password:
                server.login(smtp_user, smtp_password)
            server.send_message(email_message)
        return True
    except Exception:
        logger.exception("Failed to send alert email")
        return False


def notify_failure(stage: str, error_message: str) -> None:
    subject = f"[Clipping] Falha no pipeline: {stage}"
    body = f"Etapa: {stage}\nErro: {error_message}"
    logger.error("pipeline_failure stage=%s error=%s", stage, error_message)

    recipients_raw = _env_or_default("NOTIFY_EMAIL_TO")
    if not recipients_raw:
        logger.info("NOTIFY_EMAIL_TO not configured; skipping email alert")
        return

    recipients = [item.strip() for item in recipients_raw.split(",") if item.strip()]
    sent = send_failure_alert(subject=subject, message=body, recipients=recipients)
    logger.info("alert_email_sent=%s recipients=%d", sent, len(recipients))
