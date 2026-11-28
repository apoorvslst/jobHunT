import json
import logging
from typing import Literal
from fastapi import APIRouter, HTTPException, Query

from app.database import get_db
from app.models import ContactItem, JobDetail, JobListResponse, JobPatch, JobStats, JobSummary

logger = logging.getLogger("jobh.routes.jobs")
router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def row_to_summary(row) -> JobSummary:
    contacts_raw = json.loads(row["contacts_json"] or "[]")
    tracks_raw = json.loads(row["tracks_json"] or "[]")
    tags_raw = json.loads(row["eligibility_tags_json"] or "[]")

    row_keys = row.keys() if hasattr(row, "keys") else []
    reg = row["region"] if "region" in row_keys else None
    if not reg:
        loc = (row["location"] or "").lower()
        reg = "india" if any(k in loc for k in ["india", "bengaluru", "bangalore", "pune", "mumbai", "hyderabad", "delhi", "gurgaon", "noida"]) else "remote_global"

    return JobSummary(
        id=row["id"],
        dedup_key=row["dedup_key"],
        external_id=row["external_id"],
        source=row["source"],
        company=row["company"],
        company_domain=row["company_domain"],
        title=row["title"],
        location=row["location"],
        region=reg,
        is_remote=bool(row["is_remote"]),
        level=row["level"],
        tracks=tracks_raw,
        eligibility_tags=tags_raw,
        relevance_score=row["relevance_score"],
        stipend_or_salary=row["stipend_or_salary"],
        apply_url=row["apply_url"],
        contacts=[ContactItem(**c) for c in contacts_raw],
        has_contact=bool(row["has_contact"]),
        is_saved=bool(row["is_saved"]),
        is_applied=bool(row["is_applied"]),
        posted_at=row["posted_at"],
        discovered_at=row["discovered_at"],
    )


@router.get("", response_model=JobListResponse)
async def list_jobs(
    q: str | None = Query(None, description="Search keyword in role, company, skills, or email"),
    level: Literal["intern", "fresher"] | None = Query(None, description="Filter by level"),
    region: Literal["all", "india", "remote_global"] | None = Query(None, description="Filter by region (India vs Global Remote)"),
    track: str | None = Query(None, description="Filter by track e.g. ai-ml, fullstack, ece-embedded"),
    batch: str | None = Query(None, description="Filter by batch e.g. 2027, 2026, 2028"),
    has_stipend: bool | None = Query(None, description="Only jobs with disclosed salary/stipend"),
    remote: bool | None = Query(None, description="Only remote jobs"),
    has_contact: bool | None = Query(None, description="Only jobs with recruiter contact"),
    saved: bool | None = Query(None, description="Only saved / bookmarked jobs"),
    source: str | None = Query(None, description="Filter by source e.g. greenhouse, lever, ashby, hackernews"),
    sort_by: Literal["recent", "relevance"] = Query("recent", description="Sort by recent (default) or relevance score"),
    limit: int = Query(60, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    where_clauses: list[str] = []
    params: list[object] = []

    # Full-text search via FTS5 prefix matching
    if q and q.strip():
        sanitized = "".join(c for c in q if c.isalnum() or c in " -_").strip()
        if sanitized:
            fts_term = f'"{sanitized}"*'
            where_clauses.append(
                "jobs.id IN (SELECT rowid FROM jobs_fts WHERE jobs_fts MATCH ?)"
            )
            params.append(fts_term)

    if level:
        where_clauses.append("jobs.level = ?")
        params.append(level)

    if region and region != "all":
        where_clauses.append("jobs.region = ?")
        params.append(region)

    if track and track != "all":
        where_clauses.append("jobs.tracks_json LIKE ?")
        params.append(f'%"{track}"%')

    if batch and batch != "all":
        where_clauses.append("jobs.eligibility_tags_json LIKE ?")
        params.append(f'%"{batch}%"')

    if has_stipend is True:
        where_clauses.append("jobs.stipend_or_salary IS NOT NULL AND jobs.stipend_or_salary != ''")

    if remote is True:
        where_clauses.append("jobs.is_remote = 1")

    if has_contact is True:
        where_clauses.append("jobs.has_contact = 1")

    if saved is True:
        where_clauses.append("jobs.is_saved = 1")

    if source:
        where_clauses.append("jobs.source = ?")
        params.append(source.lower())

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    async with get_db() as db:
        # Get total matching count
        count_sql = f"SELECT COUNT(*) AS cnt FROM jobs {where_sql}"
        async with db.execute(count_sql, tuple(params)) as c_cursor:
            c_row = await c_cursor.fetchone()
            total = c_row["cnt"] if c_row else 0

        # Order: Recent by default (posted_at / discovered_at), or by relevance
        if sort_by == "relevance":
            order_clause = "jobs.relevance_score DESC, jobs.discovered_at DESC, jobs.id DESC"
        else:
            order_clause = "COALESCE(NULLIF(jobs.posted_at, ''), jobs.discovered_at) DESC, jobs.discovered_at DESC, jobs.id DESC"

        query_sql = f"""
            SELECT * FROM jobs
            {where_sql}
            ORDER BY {order_clause}
            LIMIT ? OFFSET ?
        """
        async with db.execute(query_sql, tuple(params + [limit, offset])) as cursor:
            rows = await cursor.fetchall()
            items = [row_to_summary(r) for r in rows]

        # Calculate overall stats
        stats_sql = """
            SELECT
                COUNT(*) as total_active,
                SUM(CASE WHEN region = 'india' THEN 1 ELSE 0 END) as india_count,
                SUM(CASE WHEN region = 'remote_global' THEN 1 ELSE 0 END) as remote_global_count,
                SUM(CASE WHEN level = 'intern' THEN 1 ELSE 0 END) as intern_count,
                SUM(CASE WHEN level = 'fresher' THEN 1 ELSE 0 END) as fresher_count,
                SUM(CASE WHEN has_contact = 1 THEN 1 ELSE 0 END) as with_contact_count,
                SUM(CASE WHEN discovered_at >= datetime('now', '-24 hours') THEN 1 ELSE 0 END) as last_24h_count
            FROM jobs
        """
        async with db.execute(stats_sql) as s_cursor:
            s_row = await s_cursor.fetchone()
            stats = JobStats(
                total_active=s_row["total_active"] or 0,
                india_count=s_row["india_count"] or 0,
                remote_global_count=s_row["remote_global_count"] or 0,
                intern_count=s_row["intern_count"] or 0,
                fresher_count=s_row["fresher_count"] or 0,
                with_contact_count=s_row["with_contact_count"] or 0,
                last_24h_count=s_row["last_24h_count"] or 0,
            )

    return JobListResponse(items=items, total=total, stats=stats)


@router.get("/{job_id}", response_model=JobDetail)
async def get_job(job_id: int):
    async with get_db() as db:
        async with db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)) as cursor:
            row = await cursor.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Job not found")

            summary = row_to_summary(row)
            return JobDetail(
                **summary.model_dump(),
                description_text=row["description_text"] or "",
            )


@router.patch("/{job_id}", response_model=JobDetail)
async def update_job(job_id: int, patch: JobPatch):
    updates: list[str] = []
    params: list[object] = []

    if patch.is_saved is not None:
        updates.append("is_saved = ?")
        params.append(1 if patch.is_saved else 0)

    if patch.is_applied is not None:
        updates.append("is_applied = ?")
        params.append(1 if patch.is_applied else 0)

    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided to update")

    params.append(job_id)

    async with get_db() as db:
        await db.execute(
            f"UPDATE jobs SET {', '.join(updates)} WHERE id = ?",
            tuple(params),
        )
        await db.commit()

        async with db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)) as cursor:
            row = await cursor.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Job not found")

            summary = row_to_summary(row)
            return JobDetail(
                **summary.model_dump(),
                description_text=row["description_text"] or "",
            )
