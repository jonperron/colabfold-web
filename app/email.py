import logging
import os

import requests

logger = logging.getLogger(__name__)


def send_email(to: str, subject: str, body: str) -> None:
    api_key = os.environ.get("MAILGUN_API_KEY", "")
    domain = os.environ.get("MAILGUN_DOMAIN", "")
    from_ = os.environ.get("MAILGUN_FROM", f"ColabFold <noreply@{domain}>")

    if not api_key or not domain:
        logger.warning("Mailgun not configured — email suppressed: %s → %s", to, subject)
        return

    try:
        resp = requests.post(
            f"https://api.mailgun.net/v3/{domain}/messages",
            auth=("api", api_key),
            data={"from": from_, "to": [to], "subject": subject, "text": body},
            timeout=15,
        )
        resp.raise_for_status()
        logger.info("Email sent to %s: %s", to, subject)
    except Exception as exc:
        # Email failure must never propagate — the task result is what matters
        logger.error("Failed to send email to %s: %s", to, exc)
