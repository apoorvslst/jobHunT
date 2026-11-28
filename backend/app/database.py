import json
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
import aiosqlite

from app.config import settings

logger = logging.getLogger("jobh.database")

SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dedup_key TEXT NOT NULL UNIQUE,
    fuzzy_key TEXT NOT NULL,
    external_id TEXT NOT NULL,
    source TEXT NOT NULL,
    company TEXT NOT NULL,
    company_domain TEXT,
    title TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT 'Unspecified',
    region TEXT NOT NULL DEFAULT 'india',
    is_remote INTEGER NOT NULL DEFAULT 0,
    level TEXT NOT NULL,
    tracks_json TEXT NOT NULL DEFAULT '[]',
    eligibility_tags_json TEXT NOT NULL DEFAULT '[]',
    relevance_score INTEGER NOT NULL DEFAULT 50,
    stipend_or_salary TEXT,
    apply_url TEXT NOT NULL,
    description_text TEXT NOT NULL,
    contacts_json TEXT NOT NULL DEFAULT '[]',
    has_contact INTEGER NOT NULL DEFAULT 0,
    is_saved INTEGER NOT NULL DEFAULT 0,
    is_applied INTEGER NOT NULL DEFAULT 0,
    posted_at TEXT,
    discovered_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_discovered ON jobs(discovered_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_fuzzy ON jobs(fuzzy_key);
CREATE INDEX IF NOT EXISTS idx_jobs_region ON jobs(region);
CREATE INDEX IF NOT EXISTS idx_jobs_level ON jobs(level);
CREATE INDEX IF NOT EXISTS idx_jobs_has_contact ON jobs(has_contact);
CREATE INDEX IF NOT EXISTS idx_jobs_source ON jobs(source);

CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    adapter TEXT NOT NULL,
    identifier TEXT NOT NULL,
    display_name TEXT NOT NULL,
    poll_interval_sec INTEGER NOT NULL DEFAULT 90,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_etag TEXT,
    last_polled_at TEXT,
    last_status TEXT NOT NULL DEFAULT 'pending',
    last_error TEXT,
    jobs_found_count INTEGER NOT NULL DEFAULT 0,
    UNIQUE(adapter, identifier)
);

CREATE TABLE IF NOT EXISTS company_contacts_cache (
    domain TEXT PRIMARY KEY,
    contacts_json TEXT NOT NULL DEFAULT '[]',
    checked_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS outreach_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient_email TEXT NOT NULL,
    recipient_name TEXT,
    company TEXT,
    subject TEXT NOT NULL,
    body_text TEXT NOT NULL,
    has_attachment INTEGER NOT NULL DEFAULT 0,
    attachment_name TEXT,
    status TEXT NOT NULL DEFAULT 'sent',
    error_message TEXT,
    sent_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_email_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    sender_name TEXT NOT NULL DEFAULT '',
    sender_email TEXT NOT NULL DEFAULT '',
    smtp_host TEXT NOT NULL DEFAULT 'smtp.gmail.com',
    smtp_port INTEGER NOT NULL DEFAULT 587,
    smtp_user TEXT NOT NULL DEFAULT '',
    smtp_password TEXT NOT NULL DEFAULT '',
    use_tls INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recruiter_contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recruiter_name TEXT NOT NULL,
    company_name TEXT NOT NULL,
    domain TEXT,
    email TEXT NOT NULL,
    phone TEXT,
    source TEXT NOT NULL DEFAULT 'verified_public_source',
    notes TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(recruiter_name, company_name, email)
);
CREATE INDEX IF NOT EXISTS idx_recruiter_contacts_lookup ON recruiter_contacts(recruiter_name, company_name);

"""

FTS_SCHEMA_SQL = """
CREATE VIRTUAL TABLE IF NOT EXISTS jobs_fts USING fts5(
    title,
    company,
    location,
    region,
    tracks_json,
    contacts_json,
    description_text,
    content='jobs',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS jobs_ai AFTER INSERT ON jobs BEGIN
    INSERT INTO jobs_fts(rowid, title, company, location, region, tracks_json, contacts_json, description_text)
    VALUES (new.id, new.title, new.company, new.location, new.region, new.tracks_json, new.contacts_json, new.description_text);
END;

CREATE TRIGGER IF NOT EXISTS jobs_ad AFTER DELETE ON jobs BEGIN
    INSERT INTO jobs_fts(jobs_fts, rowid, title, company, location, region, tracks_json, contacts_json, description_text)
    VALUES ('delete', old.id, old.title, old.company, old.location, old.region, old.tracks_json, old.contacts_json, old.description_text);
END;

CREATE TRIGGER IF NOT EXISTS jobs_au AFTER UPDATE ON jobs BEGIN
    INSERT INTO jobs_fts(jobs_fts, rowid, title, company, location, region, tracks_json, contacts_json, description_text)
    VALUES ('delete', old.id, old.title, old.company, old.location, old.region, old.tracks_json, old.contacts_json, old.description_text);
    INSERT INTO jobs_fts(rowid, title, company, location, region, tracks_json, contacts_json, description_text)
    VALUES (new.id, new.title, new.company, new.location, new.region, new.tracks_json, new.contacts_json, new.description_text);
END;
"""


def get_db_path() -> Path:
    p = Path(settings.db_path)
    if not p.is_absolute():
        p = Path(__file__).resolve().parent.parent / p
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


@asynccontextmanager
async def get_db() -> AsyncGenerator[aiosqlite.Connection, None]:
    db_file = get_db_path()
    async with aiosqlite.connect(str(db_file)) as conn:
        conn.row_factory = aiosqlite.Row
        await conn.execute("PRAGMA journal_mode = WAL;")
        await conn.execute("PRAGMA synchronous = NORMAL;")
        await conn.execute("PRAGMA foreign_keys = ON;")
        await conn.execute("PRAGMA busy_timeout = 5000;")
        yield conn


async def init_db() -> None:
    db_file = get_db_path()
    logger.info("Initializing database at %s", db_file)
    async with aiosqlite.connect(str(db_file)) as conn:
        await conn.executescript(SCHEMA_SQL)
        # Check if region column exists on older DB
        try:
            await conn.execute("ALTER TABLE jobs ADD COLUMN region TEXT NOT NULL DEFAULT 'india'")
            await conn.commit()
        except Exception:
            pass

        try:
            await conn.executescript(FTS_SCHEMA_SQL)
        except Exception as e:
            logger.debug("FTS notice: %s", e)
        await conn.commit()
    await seed_sources()
    await seed_verified_recruiter_contacts()
    try:
        from app.seed_jobs import seed_verified_open_roles
        await seed_verified_open_roles()
    except Exception as e:
        logger.warning("Notice on seeding open roles: %s", e)


async def seed_verified_recruiter_contacts() -> None:
    seed_contacts = [
        ("Arshia Verma", "Meesho", "meesho.com", "arshiawork22@gmail.com", "Public Hiring Email (LinkedIn / Google Search)", "Direct recruitment address used for student & fresher applications"),
    ]
    async with get_db() as db:
        for name, company, domain, email, source, notes in seed_contacts:
            await db.execute(
                """
                INSERT OR IGNORE INTO recruiter_contacts (recruiter_name, company_name, domain, email, source, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (name, company, domain, email, source, notes),
            )
        await db.commit()
    logger.info("Seeded verified recruiter contacts into database")


async def seed_sources() -> None:
    sources_json_path = Path(__file__).resolve().parent.parent / "config" / "sources.json"
    if not sources_json_path.exists():
        logger.warning("Sources config not found at %s", sources_json_path)
        return

    try:
        data = json.loads(sources_json_path.read_text(encoding="utf-8"))
    except Exception as e:
        logger.error("Failed to parse %s: %s", sources_json_path, e)
        return

    async with get_db() as db:
        # Keep track of active keys
        active_keys = set()
        for item in data:
            key = (item["adapter"], item["identifier"])
            active_keys.add(key)
            await db.execute(
                """
                INSERT INTO sources (adapter, identifier, display_name, poll_interval_sec, enabled)
                VALUES (?, ?, ?, ?, 1)
                ON CONFLICT(adapter, identifier) DO UPDATE SET
                    display_name = excluded.display_name,
                    poll_interval_sec = excluded.poll_interval_sec,
                    enabled = 1
                """,
                (
                    item["adapter"],
                    item["identifier"],
                    item["display_name"],
                    item.get("poll_interval_sec", 90),
                ),
            )
        # Disable sources no longer in sources.json
        async with db.execute("SELECT id, adapter, identifier FROM sources") as cursor:
            all_rows = await cursor.fetchall()
            for r in all_rows:
                if (r["adapter"], r["identifier"]) not in active_keys:
                    await db.execute("UPDATE sources SET enabled = 0 WHERE id = ?", (r["id"],))
        await db.commit()
    logger.info("Seeded %d sources into database", len(data))
