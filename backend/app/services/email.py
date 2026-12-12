"""Email delivery over SMTP.

Works with any SMTP provider: Gmail app password, Resend, Brevo, Mailgun,
Amazon SES SMTP, or a company mail server. Keys stay in the backend .env.

When SMTP is not configured the caller may show the code in the server console
(development only). The code is never printed in production.
"""
import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailNotConfigured(Exception):
    """SMTP settings are incomplete."""


class EmailSendError(Exception):
    """The mail server refused the message or could not be reached."""


def email_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_FROM)


def _build_message(to_email: str, username: str, code: str) -> EmailMessage:
    sender = formataddr((settings.SMTP_FROM_NAME, settings.SMTP_FROM))
    minutes = settings.VERIFICATION_CODE_TTL_MINUTES
    message = EmailMessage()
    message["Subject"] = f"{code} is your RAILSETU verification code"
    message["From"] = sender
    message["To"] = to_email
    message.set_content(
        f"Hello {username},\n\n"
        f"Your RAILSETU verification code is: {code}\n\n"
        f"The code expires in {minutes} minutes. If you did not create a "
        "RAILSETU account, ignore this email and no account action is needed.\n\n"
        "RAILSETU — Connecting Journeys. Predicting Tomorrow."
    )
    message.add_alternative(
        f"""\
<html><body style="font-family:Arial,Helvetica,sans-serif;color:#0f172a">
  <p>Hello {username},</p>
  <p>Your RAILSETU verification code is:</p>
  <p style="font-size:30px;letter-spacing:6px;font-weight:bold;margin:18px 0">{code}</p>
  <p>The code expires in {minutes} minutes.</p>
  <p style="color:#64748b;font-size:13px">If you did not create a RAILSETU account,
  ignore this email.</p>
  <p style="color:#64748b;font-size:12px">RAILSETU — Connecting Journeys. Predicting Tomorrow.</p>
</body></html>""",
        subtype="html",
    )
    return message


def _send_sync(message: EmailMessage) -> None:
    host = settings.SMTP_HOST
    port = settings.SMTP_PORT
    timeout = settings.SMTP_TIMEOUT_SECONDS

    if settings.SMTP_SSL:
        server = smtplib.SMTP_SSL(
            host, port, timeout=timeout, context=ssl.create_default_context()
        )
    else:
        server = smtplib.SMTP(host, port, timeout=timeout)

    try:
        server.ehlo()
        if settings.SMTP_STARTTLS and not settings.SMTP_SSL:
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
        if settings.SMTP_USER:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(message)
    finally:
        try:
            server.quit()
        except smtplib.SMTPException:
            pass


def _build_reset_message(to_email: str, username: str, code: str) -> EmailMessage:
    sender = formataddr((settings.SMTP_FROM_NAME, settings.SMTP_FROM))
    minutes = settings.VERIFICATION_CODE_TTL_MINUTES
    message = EmailMessage()
    message["Subject"] = f"Reset your RAILSETU password: {code}"
    message["From"] = sender
    message["To"] = to_email
    message.set_content(
        f"Hello {username},\n\n"
        f"Use this code to set a new RAILSETU password: {code}\n\n"
        f"The code expires in {minutes} minutes. If you did not ask for a reset, "
        "ignore this email; your password stays the same.\n\n"
        "RAILSETU — Connecting Journeys. Predicting Tomorrow."
    )
    return message


async def _deliver(message: EmailMessage, to_email: str) -> None:
    if not email_configured():
        raise EmailNotConfigured("SMTP_HOST and SMTP_FROM must be set")
    try:
        # smtplib is blocking; keep it off the event loop.
        await asyncio.wait_for(
            asyncio.to_thread(_send_sync, message),
            timeout=settings.SMTP_TIMEOUT_SECONDS + 5,
        )
    except asyncio.TimeoutError:
        raise EmailSendError("The mail server did not answer in time")
    except (smtplib.SMTPException, OSError) as exc:
        logger.warning("Email to %s failed: %s", to_email, exc)
        raise EmailSendError("The mail server rejected the message")


async def send_verification_email(to_email: str, username: str, code: str) -> None:
    """Send a verification code. Raises EmailNotConfigured or EmailSendError."""
    await _deliver(_build_message(to_email, username, code), to_email)


async def send_password_reset_email(to_email: str, username: str, code: str) -> None:
    """Send a password reset code."""
    await _deliver(_build_reset_message(to_email, username, code), to_email)
