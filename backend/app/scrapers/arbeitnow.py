from datetime import datetime, timezone
import hashlib
import logging
import httpx

from app.models import RawJobPosting
from app.scrapers.base import BaseScraper

logger = logging.getLogger("jobh.arbeitnow")


class ArbeitnowScraper(BaseScraper):
    """Adapter for Arbeitnow public job board API: https://www.arbeitnow.com/api/job-board-api"""

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        url = "https://www.arbeitnow.com/api/job-board-api"
        client = await self.get_client()

        res = await client.get(url)
        if res.status_code != 200:
            res.raise_for_status()

        etag = f"hash:{hashlib.md5(res.content).hexdigest()}"
        if etag == last_etag:
            return [], last_etag

        data = res.json()
        items = data.get("data", [])
        postings: list[RawJobPosting] = []

        for it in items:
            slug = it.get("slug")
            if not slug:
                continue

            title = (it.get("title") or "").strip()
            company = it.get("company_name") or "Tech Company"
            location = it.get("location") or "Unspecified"
            is_remote = bool(it.get("remote", False)) or "remote" in location.lower()
            apply_url = it.get("url") or f"https://www.arbeitnow.com/view/{slug}"
            raw_html = it.get("description") or ""
            description_text = self.clean_html_to_text(raw_html)

            posted_at_iso = None
            if it.get("created_at"):
                try:
                    dt = datetime.fromtimestamp(it["created_at"], tz=timezone.utc)
                    posted_at_iso = dt.isoformat()
                except Exception:
                    pass

            postings.append(
                RawJobPosting(
                    external_id=slug,
                    source="arbeitnow",
                    company=company,
                    company_domain=self.extract_company_domain(apply_url),
                    title=title,
                    location=location,
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html=raw_html,
                    description_text=description_text,
                    posted_at=posted_at_iso,
                )
            )

        return postings, etag
