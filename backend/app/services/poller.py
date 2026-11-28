import asyncio
from datetime import datetime, timezone
import hashlib
import json
import logging
import re
import aiosqlite
import httpx

from app.config import settings
from app.database import get_db
from app.event_bus import event_bus
from app.models import ContactItem, JobSummary, RawJobPosting
from app.scrapers import get_scraper
from app.services.classifier import classify_job
from app.services.contact_extractor import extract_contacts
from app.services.notifier import send_job_alert

logger = logging.getLogger("jobh.poller")

_poller_task: asyncio.Task | None = None
_shutdown_event = asyncio.Event()


def compute_dedup_key(source: str, external_id: str) -> str:
    raw = f"{source.strip().lower()}:{external_id.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_fuzzy_key(company: str, title: str, location: str) -> str:
    norm_c = re.sub(r"\W+", "", company.lower())
    norm_t = re.sub(r"\W+", "", title.lower())
    norm_l = re.sub(r"\W+", "", location.lower())
    raw = f"{norm_c}|{norm_t}|{norm_l}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def probe_careers_contact(
    domain: str | None, client: httpx.AsyncClient
) -> list[ContactItem]:
    """Optional 7-day cached probe of company careers page if posting lacked contacts."""
    if not domain or not settings.enable_careers_page_probe:
        return []

    # Don't probe ATS hosts
    if any(ats in domain for ats in ["greenhouse.io", "lever.co", "ashbyhq.com", "smartrecruiters.com"]):
        return []

    now_iso = datetime.now(timezone.utc).isoformat()

    async with get_db() as db:
        async with db.execute(
            "SELECT contacts_json, checked_at FROM company_contacts_cache WHERE domain = ?",
            (domain,),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                try:
                    return [ContactItem(**c) for c in json.loads(row["contacts_json"])]
                except Exception:
                    pass

    # Probe domain /careers or /contact
    found_contacts: list[ContactItem] = []
    candidates = [f"https://{domain}/careers", f"https://{domain}/contact"]
    for url in candidates:
        try:
            res = await client.get(url, timeout=5.0)
            if res.status_code == 200:
                raw_c = extract_contacts(html=res.text, text="")
                for c in raw_c:
                    c.source = "careers_page"
                    c.confidence = "medium"
                    found_contacts.append(c)
                if found_contacts:
                    break
        except Exception:
            pass

    async with get_db() as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO company_contacts_cache (domain, contacts_json, checked_at)
            VALUES (?, ?, ?)
            """,
            (
                domain,
                json.dumps([c.model_dump() for c in found_contacts]),
                now_iso,
            ),
        )
        await db.commit()

    return found_contacts


async def poll_source_by_id(source_id: int, client: httpx.AsyncClient) -> list[JobSummary]:
    """Polls a single source, parses postings, filters, extracts contacts, and inserts into DB."""
    async with get_db() as db:
        async with db.execute(
            "SELECT id, adapter, identifier, display_name, last_etag FROM sources WHERE id = ?",
            (source_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return []
            adapter = row["adapter"]
            identifier = row["identifier"]
            display_name = row["display_name"]
            last_etag = row["last_etag"]

    scraper = get_scraper(adapter)
    if not scraper:
        logger.warning("No scraper registered for adapter '%s'", adapter)
        return []

    now_iso = datetime.now(timezone.utc).isoformat()
    newly_inserted_jobs: list[JobSummary] = []

    try:
        raw_postings, new_etag = await scraper.fetch_jobs(identifier, last_etag)

        status = "not_modified" if (not raw_postings and new_etag == last_etag) else "ok"
        error_msg = None

        if raw_postings:
            async with get_db() as db:
                for p in raw_postings:
                    # 1. Eligibility Classifier Gate
                    classification = classify_job(
                        title=p.title,
                        description_text=p.description_text,
                        location=p.location,
                        is_remote=p.is_remote,
                    )
                    if not classification:
                        continue

                    # 1b. Working Apply URL Gate: Reject empty, invalid or bot-blocking redirect walls
                    if not p.apply_url or not p.apply_url.startswith("http"):
                        continue
                    if any(b in p.apply_url.lower() for b in ["myworkdayjobs.com", "icims.com", "taleo.net", "brassring.com", "arbeitnow.ch"]):
                        continue

                    # Strict Live URL Verification: Verify the link actually resolves and does NOT say "Job not found"
                    try:
                        probe = await client.get(
                            p.apply_url,
                            headers={
                                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 jobh-bot/1.0"
                            },
                            timeout=6.0,
                            follow_redirects=True,
                        )
                        if probe.status_code in (404, 410, 500, 502, 503):
                            continue
                        probe_lower = probe.text.lower()
                        if any(phrase in probe_lower for phrase in [
                            "job not found",
                            "the job you requested was not found",
                            "no longer accepting applications",
                            "this job is no longer available",
                            "posting not found",
                            "position has been closed",
                            "this listing has expired",
                        ]):
                            continue
                    except Exception:
                        continue

                    # 2. Extract recruiter contacts from posting
                    contacts = extract_contacts(
                        html=p.description_html,
                        text=p.description_text,
                    )

                    # 3. Optional fallback probe to company website
                    if not contacts and p.company_domain:
                        extra = await probe_careers_contact(p.company_domain, client)
                        contacts.extend(extra)

                    has_contact = len(contacts) > 0
                    final_score = classification.relevance_score + (10 if has_contact else 0)
                    final_score = min(100, final_score)

                    dedup_key = compute_dedup_key(p.source, p.external_id)
                    fuzzy_key = compute_fuzzy_key(p.company, p.title, p.location)

                    # Deduplication check against recent jobs (14 days)
                    async with db.execute(
                        "SELECT id, contacts_json, has_contact FROM jobs WHERE dedup_key = ? OR (fuzzy_key = ? AND discovered_at >= datetime('now', '-14 days')) LIMIT 1",
                        (dedup_key, fuzzy_key),
                    ) as check_cursor:
                        existing = await check_cursor.fetchone()
                        if existing:
                            # If existing row had no contacts but new hit has contacts, enrich it
                            if has_contact and not existing["has_contact"]:
                                await db.execute(
                                    "UPDATE jobs SET contacts_json = ?, has_contact = 1 WHERE id = ?",
                                    (json.dumps([c.model_dump() for c in contacts]), existing["id"]),
                                )
                                await db.commit()
                            continue

                    # Insert new qualifying job
                    cursor = await db.execute(
                        """
                        INSERT INTO jobs (
                            dedup_key, fuzzy_key, external_id, source, company, company_domain,
                            title, location, region, is_remote, level, tracks_json, eligibility_tags_json,
                            relevance_score, stipend_or_salary, apply_url, description_text,
                            contacts_json, has_contact, is_saved, is_applied, posted_at, discovered_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
                        """,
                        (
                            dedup_key,
                            fuzzy_key,
                            p.external_id,
                            p.source,
                            p.company,
                            p.company_domain,
                            p.title,
                            p.location,
                            classification.region,
                            1 if p.is_remote else 0,
                            classification.level,
                            json.dumps(classification.tracks),
                            json.dumps(classification.eligibility_tags),
                            final_score,
                            classification.stipend_or_salary,
                            p.apply_url,
                            p.description_text,
                            json.dumps([c.model_dump() for c in contacts]),
                            1 if has_contact else 0,
                            p.posted_at,
                            now_iso,
                        ),
                    )
                    await db.commit()

                    job_summary = JobSummary(
                        id=cursor.lastrowid or 0,
                        dedup_key=dedup_key,
                        external_id=p.external_id,
                        source=p.source,
                        company=p.company,
                        company_domain=p.company_domain,
                        title=p.title,
                        location=p.location,
                        region=classification.region,
                        is_remote=p.is_remote,
                        level=classification.level,
                        tracks=classification.tracks,
                        eligibility_tags=classification.eligibility_tags,
                        relevance_score=final_score,
                        stipend_or_salary=classification.stipend_or_salary,
                        apply_url=p.apply_url,
                        contacts=contacts,
                        has_contact=has_contact,
                        is_saved=False,
                        is_applied=False,
                        posted_at=p.posted_at,
                        discovered_at=now_iso,
                    )
                    newly_inserted_jobs.append(job_summary)

        # Update source metadata in DB
        async with get_db() as db:
            await db.execute(
                """
                UPDATE sources
                SET last_etag = ?, last_polled_at = ?, last_status = ?, last_error = ?,
                    jobs_found_count = jobs_found_count + ?
                WHERE id = ?
                """,
                (new_etag, now_iso, status, error_msg, len(newly_inserted_jobs), source_id),
            )
            await db.commit()

    except Exception as e:
        logger.warning("Error polling source '%s' (%s): %s", display_name, identifier, e)
        async with get_db() as db:
            await db.execute(
                """
                UPDATE sources
                SET last_polled_at = ?, last_status = 'error', last_error = ?
                WHERE id = ?
                """,
                (now_iso, str(e)[:250], source_id),
            )
            await db.commit()

    return newly_inserted_jobs


async def poll_all_sources_now() -> int:
    """Manually triggers an immediate sweep across all enabled sources."""
    async with get_db() as db:
        async with db.execute("SELECT id FROM sources WHERE enabled = 1") as cursor:
            rows = await cursor.fetchall()
            source_ids = [r["id"] for r in rows]

    if not source_ids:
        return 0

    sem = asyncio.Semaphore(settings.max_concurrent_polls)
    total_new_jobs: list[JobSummary] = []

    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        async def worker(sid: int) -> None:
            async with sem:
                jobs = await poll_source_by_id(sid, client)
                total_new_jobs.extend(jobs)

        await asyncio.gather(*(worker(sid) for sid in source_ids), return_exceptions=True)

    if total_new_jobs:
        logger.info("Poll sweep discovered %d new qualifying student jobs!", len(total_new_jobs))
        # Broadcast via SSE
        await event_bus.publish({
            "type": "new_jobs",
            "jobs": [j.model_dump() for j in total_new_jobs],
        })
        # Dispatch push notifications
        for j in total_new_jobs:
            asyncio.create_task(send_job_alert(j))

    return len(total_new_jobs)


async def poller_loop() -> None:
    """Continuous background scheduler that periodically checks and polls sources."""
    logger.info("Starting background poller loop (tick: %ds)...", settings.poll_tick_seconds)
    # Staggered startup delay so FastAPI finishes binding port first
    await asyncio.sleep(2.0)
    # Initial immediate sweep
    await poll_all_sources_now()

    while not _shutdown_event.is_set():
        try:
            await asyncio.sleep(settings.poll_tick_seconds)
            if _shutdown_event.is_set():
                break

            # Find sources that are due for polling
            now_iso = datetime.now(timezone.utc).isoformat()
            due_ids: list[int] = []
            async with get_db() as db:
                async with db.execute(
                    """
                    SELECT id FROM sources
                    WHERE enabled = 1
                      AND (
                        last_polled_at IS NULL
                        OR (strftime('%s', 'now') - strftime('%s', last_polled_at)) >= poll_interval_sec
                      )
                    LIMIT 20
                    """
                ) as cursor:
                    rows = await cursor.fetchall()
                    due_ids = [r["id"] for r in rows]

            if not due_ids:
                continue

            sem = asyncio.Semaphore(settings.max_concurrent_polls)
            new_jobs: list[JobSummary] = []

            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                async def worker(sid: int) -> None:
                    async with sem:
                        res = await poll_source_by_id(sid, client)
                        new_jobs.extend(res)

                await asyncio.gather(*(worker(sid) for sid in due_ids), return_exceptions=True)

            if new_jobs:
                logger.info("Poller discovered %d new jobs!", len(new_jobs))
                await event_bus.publish({
                    "type": "new_jobs",
                    "jobs": [j.model_dump() for j in new_jobs],
                })
                for j in new_jobs:
                    asyncio.create_task(send_job_alert(j))

        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error("Error in poller_loop: %s", e)
            await asyncio.sleep(5.0)


def start_background_poller() -> None:
    global _poller_task
    _shutdown_event.clear()
    _poller_task = asyncio.create_task(poller_loop())


def stop_background_poller() -> None:
    global _poller_task
    _shutdown_event.set()
    if _poller_task:
        _poller_task.cancel()
        _poller_task = None
