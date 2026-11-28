import logging
import httpx

from app.config import settings
from app.models import JobSummary

logger = logging.getLogger("jobh.notifier")


async def send_job_alert(job: JobSummary) -> None:
    """Dispatches real-time push alerts to Discord and Telegram if configured."""
    if job.relevance_score < settings.notify_min_score:
        return

    contact_str = "None"
    if job.contacts:
        contact_str = ", ".join(f"{c.type}:{c.value}" for c in job.contacts[:2])

    tags_str = ", ".join(job.eligibility_tags)
    tracks_str = ", ".join(job.tracks)

    msg = (
        f"🚨 **NEW [{job.level.upper()}] JOB DROP**\n"
        f"**{job.title}** @ **{job.company}**\n"
        f"📍 Location: {job.location} | Remote: {'Yes' if job.is_remote else 'No'}\n"
        f"🏷️ Tracks: {tracks_str} | Tags: {tags_str}\n"
        f"📞 Recruiter Contact: {contact_str}\n"
        f"🔗 Apply Directly: {job.apply_url}"
    )

    async with httpx.AsyncClient(timeout=8.0) as client:
        # Discord Webhook
        if settings.discord_webhook_url:
            try:
                await client.post(
                    settings.discord_webhook_url,
                    json={
                        "content": msg,
                        "username": "jobh alert",
                    },
                )
            except Exception as e:
                logger.warning("Failed sending Discord alert: %s", e)

        # Telegram Bot
        if settings.telegram_bot_token and settings.telegram_chat_id:
            try:
                tg_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
                await client.post(
                    tg_url,
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "text": msg,
                        "disable_web_page_preview": False,
                    },
                )
            except Exception as e:
                logger.warning("Failed sending Telegram alert: %s", e)
