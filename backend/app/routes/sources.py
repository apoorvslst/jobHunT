import asyncio
import logging
import time
import httpx
from fastapi import APIRouter, HTTPException

from app.database import get_db
from app.event_bus import event_bus
from app.models import HealthResponse, SourceCreate, SourceOut, SourcePatch
from app.scrapers import get_scraper
from app.services.poller import poll_all_sources_now

logger = logging.getLogger("jobh.routes.sources")
router = APIRouter(tags=["sources"])

_start_time = time.time()


@router.get("/api/sources", response_model=list[SourceOut])
async def list_sources():
    async with get_db() as db:
        async with db.execute(
            """
            SELECT id, adapter, identifier, display_name, poll_interval_sec,
                   enabled, last_etag, last_polled_at, last_status, last_error, jobs_found_count
            FROM sources
            ORDER BY adapter ASC, display_name ASC
            """
        ) as cursor:
            rows = await cursor.fetchall()
            return [
                SourceOut(
                    id=r["id"],
                    adapter=r["adapter"],
                    identifier=r["identifier"],
                    display_name=r["display_name"],
                    poll_interval_sec=r["poll_interval_sec"],
                    enabled=bool(r["enabled"]),
                    last_etag=r["last_etag"],
                    last_polled_at=r["last_polled_at"],
                    last_status=r["last_status"],
                    last_error=r["last_error"],
                    jobs_found_count=r["jobs_found_count"],
                )
                for r in rows
            ]


@router.post("/api/sources", response_model=SourceOut, status_code=201)
async def add_source(source_in: SourceCreate):
    scraper = get_scraper(source_in.adapter)
    if not scraper:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown adapter '{source_in.adapter}'. Valid: greenhouse, lever, ashby, smartrecruiters, hackernews, arbeitnow, rss, github",
        )

    # Perform a 1-shot test fetch to confirm identifier / URL works
    try:
        await scraper.fetch_jobs(source_in.identifier)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(
                status_code=400,
                detail=f"Source verification failed: {source_in.adapter} board '{source_in.identifier}' returned 404 Not Found.",
            )
        raise HTTPException(
            status_code=400,
            detail=f"Source test fetch failed with HTTP {e.response.status_code}: {e}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Source test fetch failed: {e}",
        )

    async with get_db() as db:
        try:
            cursor = await db.execute(
                """
                INSERT INTO sources (adapter, identifier, display_name, poll_interval_sec, enabled)
                VALUES (?, ?, ?, ?, 1)
                """,
                (
                    source_in.adapter.lower().strip(),
                    source_in.identifier.strip(),
                    source_in.display_name.strip(),
                    source_in.poll_interval_sec,
                ),
            )
            await db.commit()
            new_id = cursor.lastrowid
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Source already exists or invalid: {e}")

        async with db.execute("SELECT * FROM sources WHERE id = ?", (new_id,)) as cur:
            r = await cur.fetchone()
            # Trigger immediate background poll
            asyncio.create_task(poll_all_sources_now())
            return SourceOut(
                id=r["id"],
                adapter=r["adapter"],
                identifier=r["identifier"],
                display_name=r["display_name"],
                poll_interval_sec=r["poll_interval_sec"],
                enabled=bool(r["enabled"]),
                last_etag=r["last_etag"],
                last_polled_at=r["last_polled_at"],
                last_status=r["last_status"],
                last_error=r["last_error"],
                jobs_found_count=r["jobs_found_count"],
            )


@router.patch("/api/sources/{source_id}", response_model=SourceOut)
async def update_source(source_id: int, patch: SourcePatch):
    updates: list[str] = []
    params: list[object] = []

    if patch.enabled is not None:
        updates.append("enabled = ?")
        params.append(1 if patch.enabled else 0)
    if patch.poll_interval_sec is not None:
        updates.append("poll_interval_sec = ?")
        params.append(patch.poll_interval_sec)

    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")

    params.append(source_id)

    async with get_db() as db:
        await db.execute(
            f"UPDATE sources SET {', '.join(updates)} WHERE id = ?",
            tuple(params),
        )
        await db.commit()

        async with db.execute("SELECT * FROM sources WHERE id = ?", (source_id,)) as cur:
            r = await cur.fetchone()
            if not r:
                raise HTTPException(status_code=404, detail="Source not found")
            return SourceOut(
                id=r["id"],
                adapter=r["adapter"],
                identifier=r["identifier"],
                display_name=r["display_name"],
                poll_interval_sec=r["poll_interval_sec"],
                enabled=bool(r["enabled"]),
                last_etag=r["last_etag"],
                last_polled_at=r["last_polled_at"],
                last_status=r["last_status"],
                last_error=r["last_error"],
                jobs_found_count=r["jobs_found_count"],
            )


@router.delete("/api/sources/{source_id}", status_code=204)
async def delete_source(source_id: int):
    async with get_db() as db:
        await db.execute("DELETE FROM sources WHERE id = ?", (source_id,))
        await db.commit()


@router.post("/api/sources/poll-now", status_code=202)
async def trigger_poll_now():
    """Wakes the poller and triggers an immediate sweep across all enabled sources."""
    asyncio.create_task(poll_all_sources_now())
    return {"message": "Poll sweep triggered"}


@router.get("/api/health", response_model=HealthResponse)
async def health_check():
    sources_enabled = 0
    db_status = "ok"
    try:
        async with get_db() as db:
            async with db.execute("SELECT COUNT(*) as cnt FROM sources WHERE enabled = 1") as cur:
                r = await cur.fetchone()
                sources_enabled = r["cnt"] if r else 0
    except Exception as e:
        db_status = f"error: {e}"

    uptime = int(time.time() - _start_time)

    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        db=db_status,
        sse_clients=event_bus.client_count,
        sources_enabled=sources_enabled,
        uptime_sec=uptime,
    )
