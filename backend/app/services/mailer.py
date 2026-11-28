import asyncio
from datetime import datetime, timezone
import email.utils
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
import smtplib
from typing import Any
from pydantic import BaseModel, Field

from app.database import get_db

logger = logging.getLogger("jobh.mailer")


class EmailSettings(BaseModel):
    sender_name: str = ""
    sender_email: str = ""
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    use_tls: bool = True
    # Optional Free API Keys
    hunter_api_key: str = ""
    google_cse_api_key: str = ""
    google_cse_cx: str = ""
    serpapi_key: str = ""
    gemini_api_key: str = ""


class SendEmailPayload(BaseModel):
    to_email: str
    to_name: str = ""
    company: str = ""
    subject: str
    body_text: str
    custom_smtp: EmailSettings | None = None


class SendEmailResult(BaseModel):
    success: bool
    recipient_email: str
    message_id: str | None = None
    error: str | None = None


class OutreachLogItem(BaseModel):
    id: int
    recipient_email: str
    recipient_name: str | None
    company: str | None
    subject: str
    body_text: str
    has_attachment: bool
    attachment_name: str | None
    status: str
    error_message: str | None
    sent_at: str


DEFAULT_TEMPLATES = [
    {
        "id": "internship_cold_pitch",
        "title": "Summer 2026/2027 Internship Outreach (CSE/ECE/AI)",
        "subject": "Application: {target_position} at {company} - {candidate_name} ({candidate_college})",
        "body": """Hi {recruiter_name},

Hope you are doing well!

I noticed that {company} is building exceptional tech products, and I am writing to express my strong interest in the {target_position} role for the upcoming term.

I am currently a pre-final / final year student at {candidate_college} majoring in {candidate_branch}. Here is a quick snapshot of what I bring to the table:
• Proficient in: {key_skills}
• Relevant Projects: {projects_summary}
• GitHub: {github_url} | LinkedIn: {linkedin_url}

I have attached my resume for your review. I would love an opportunity to interview or discuss how I can contribute to {company}'s engineering team for the {target_position} opening.

Thank you so much for your time and consideration!

Best regards,
{candidate_name}
{candidate_phone}
{candidate_email}""",
    },
    {
        "id": "fresher_sde_pitch",
        "title": "Fresher / SDE-1 Application (New Grad)",
        "subject": "Application: {target_position} at {company} - {candidate_name}",
        "body": """Hi {recruiter_name},

I hope this email finds you well.

I am reaching out regarding the {target_position} opening at {company}. Having followed {company}'s tech innovations, I would love to contribute to your engineering team.

A bit about my background:
• Education: B.Tech in {candidate_branch}, {candidate_college} (Class of {grad_year})
• Core Technical Skills: {key_skills}
• Experience & Projects: Built high-performance full-stack & distributed backend services ({projects_summary})
• Portfolio: {portfolio_url} | GitHub: {github_url}

Please find my resume attached. I would be grateful for the chance to connect or be considered for {company}'s {target_position} team.

Warm regards,
{candidate_name}
{candidate_phone}
{candidate_email}""",
    },
    {
        "id": "quick_referral_request",
        "title": "Brief Recruiter Referral / Inquiry",
        "subject": "Inquiry: {target_position} at {company} - {candidate_name}",
        "body": """Hi {recruiter_name},

I hope you are having a productive week!

I saw {company}'s recent postings and engineering work, and wanted to reach out directly regarding the {target_position} role. 

I am a {candidate_branch} student from {candidate_college} with hands-on experience in {key_skills}. I have attached my resume for your consideration.

Would you be open to a quick 5-minute chat or passing my profile to the hiring team for this opening?

Thanks a lot,
{candidate_name}
{candidate_email}""",
    },
]


async def get_saved_email_settings() -> EmailSettings:
    """Loads saved SMTP credentials and API keys from database or defaults."""
    async with get_db() as db:
        async with db.execute(
            """
            SELECT sender_name, sender_email, smtp_host, smtp_port, smtp_user, smtp_password, use_tls,
                   COALESCE(hunter_api_key, '') AS hunter_api_key,
                   COALESCE(google_cse_api_key, '') AS google_cse_api_key,
                   COALESCE(google_cse_cx, '') AS google_cse_cx,
                   COALESCE(serpapi_key, '') AS serpapi_key,
                   COALESCE(gemini_api_key, '') AS gemini_api_key
            FROM user_email_settings WHERE id = 1
            """
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return EmailSettings(
                    sender_name=row["sender_name"] or "",
                    sender_email=row["sender_email"] or "",
                    smtp_host=row["smtp_host"] or "smtp.gmail.com",
                    smtp_port=row["smtp_port"] or 587,
                    smtp_user=row["smtp_user"] or "",
                    smtp_password=row["smtp_password"] or "",
                    use_tls=bool(row["use_tls"]),
                    hunter_api_key=row["hunter_api_key"] or "",
                    google_cse_api_key=row["google_cse_api_key"] or "",
                    google_cse_cx=row["google_cse_cx"] or "",
                    serpapi_key=row["serpapi_key"] or "",
                    gemini_api_key=row["gemini_api_key"] or "",
                )
    return EmailSettings()


async def save_email_settings(settings: EmailSettings) -> None:
    """Saves SMTP credentials and API keys to database."""
    now_iso = datetime.now(timezone.utc).isoformat()
    async with get_db() as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO user_email_settings (
                id, sender_name, sender_email, smtp_host, smtp_port, smtp_user, smtp_password, use_tls,
                hunter_api_key, google_cse_api_key, google_cse_cx, serpapi_key, gemini_api_key, updated_at
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                settings.sender_name,
                settings.sender_email,
                settings.smtp_host,
                settings.smtp_port,
                settings.smtp_user,
                settings.smtp_password,
                1 if settings.use_tls else 0,
                settings.hunter_api_key.strip(),
                settings.google_cse_api_key.strip(),
                settings.google_cse_cx.strip(),
                settings.serpapi_key.strip(),
                settings.gemini_api_key.strip(),
                now_iso,
            ),
        )
        await db.commit()


def _send_smtp_sync(
    settings: EmailSettings,
    to_email: str,
    subject: str,
    body_text: str,
    attachment_bytes: bytes | None = None,
    attachment_name: str | None = None,
) -> str:
    """Synchronous SMTP mail delivery with MIME multipart and resume attachment."""
    if not settings.smtp_user or not settings.smtp_password:
        raise ValueError("SMTP credentials missing. Please configure your email & password in Outreach Settings.")

    from_addr = settings.sender_email or settings.smtp_user
    msg = MIMEMultipart()
    msg["From"] = f"{settings.sender_name} <{from_addr}>" if settings.sender_name else from_addr
    msg["To"] = to_email
    msg["Subject"] = subject
    msg["Date"] = email.utils.formatdate(localtime=True)
    msg["Message-ID"] = email.utils.make_msgid()

    # Plain text body
    msg.attach(MIMEText(body_text, "plain", "utf-8"))

    # Attachment if provided (e.g. Resume PDF / DOCX)
    if attachment_bytes and attachment_name:
        part = MIMEApplication(attachment_bytes, Name=attachment_name)
        part["Content-Disposition"] = f'attachment; filename="{attachment_name}"'
        msg.attach(part)

    # Connect to SMTP server
    if settings.smtp_port == 465:
        # SSL
        server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=12)
    else:
        # Standard STARTTLS (587 or 25)
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=12)
        if settings.use_tls:
            server.ehlo()
            server.starttls()
            server.ehlo()

    server.login(settings.smtp_user, settings.smtp_password)
    server.sendmail(from_addr, [to_email], msg.as_string())
    server.quit()

    return msg["Message-ID"]


async def send_cold_email(
    to_email: str,
    to_name: str,
    company: str,
    subject: str,
    body_text: str,
    attachment_bytes: bytes | None = None,
    attachment_name: str | None = None,
    custom_smtp: EmailSettings | None = None,
) -> SendEmailResult:
    """Dispatches cold outreach email and logs result to SQLite database."""
    settings = custom_smtp or await get_saved_email_settings()
    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        msg_id = await asyncio.to_thread(
            _send_smtp_sync,
            settings=settings,
            to_email=to_email,
            subject=subject,
            body_text=body_text,
            attachment_bytes=attachment_bytes,
            attachment_name=attachment_name,
        )

        # Log success to DB
        async with get_db() as db:
            await db.execute(
                """
                INSERT INTO outreach_logs (
                    recipient_email, recipient_name, company, subject, body_text,
                    has_attachment, attachment_name, status, sent_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'sent', ?)
                """,
                (
                    to_email,
                    to_name,
                    company,
                    subject,
                    body_text,
                    1 if attachment_bytes else 0,
                    attachment_name,
                    now_iso,
                ),
            )
            await db.commit()

        return SendEmailResult(success=True, recipient_email=to_email, message_id=msg_id)

    except Exception as e:
        logger.error("Failed to send outreach email to %s: %s", to_email, e)
        error_str = str(e)

        # Log failure to DB
        async with get_db() as db:
            await db.execute(
                """
                INSERT INTO outreach_logs (
                    recipient_email, recipient_name, company, subject, body_text,
                    has_attachment, attachment_name, status, error_message, sent_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'failed', ?, ?)
                """,
                (
                    to_email,
                    to_name,
                    company,
                    subject,
                    body_text,
                    1 if attachment_bytes else 0,
                    attachment_name,
                    error_str,
                    now_iso,
                ),
            )
            await db.commit()

        return SendEmailResult(success=False, recipient_email=to_email, error=error_str)


async def get_outreach_history(limit: int = 50) -> list[OutreachLogItem]:
    """Retrieves sent email log history from database."""
    async with get_db() as db:
        async with db.execute(
            """
            SELECT id, recipient_email, recipient_name, company, subject, body_text,
                   has_attachment, attachment_name, status, error_message, sent_at
            FROM outreach_logs
            ORDER BY sent_at DESC
            LIMIT ?
            """,
            (limit,),
        ) as cursor:
            rows = await cursor.fetchall()
            return [
                OutreachLogItem(
                    id=r["id"],
                    recipient_email=r["recipient_email"],
                    recipient_name=r["recipient_name"],
                    company=r["company"],
                    subject=r["subject"],
                    body_text=r["body_text"],
                    has_attachment=bool(r["has_attachment"]),
                    attachment_name=r["attachment_name"],
                    status=r["status"],
                    error_message=r["error_message"],
                    sent_at=r["sent_at"],
                )
                for r in rows
            ]
