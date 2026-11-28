import hashlib
import logging
from urllib.parse import quote_plus
import httpx

from app.config import settings
from app.models import RawJobPosting
from app.scrapers.base import BaseScraper

logger = logging.getLogger("jobh.adzuna")


class AdzunaScraper(BaseScraper):
    """Optional adapter for Adzuna API when free API keys are provided."""

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        app_id = settings.adzuna_app_id
        app_key = settings.adzuna_app_key
        if not app_id or not app_key:
            return [], last_etag

        country = identifier.lower().strip() or "in"
        client = await self.get_client()

        query = quote_plus("software intern fresher junior")
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1?app_id={app_id}&app_key={app_key}&results_per_page=40&what_or={query}&sort_by=date"

        res = await client.get(url)
        if res.status_code != 200:
            logger.warning("Adzuna error status %d", res.status_code)
            return [], last_etag

        etag = f"hash:{hashlib.md5(res.content).hexdigest()}"
        if etag == last_etag:
            return [], last_etag

        data = res.json()
        results = data.get("results", [])
        postings: list[RawJobPosting] = []

        for r in results:
            job_id = str(r.get("id"))
            title = (r.get("title") or "").strip()
            company_obj = r.get("company") or {}
            company = company_obj.get("display_name") or "Tech Company"
            loc_obj = r.get("location") or {}
            location = loc_obj.get("display_name") or "Unspecified"
            is_remote = "remote" in location.lower() or "remote" in title.lower()
            apply_url = r.get("redirect_url") or ""
            description_text = r.get("description") or ""

            postings.append(
                RawJobPosting(
                    external_id=job_id,
                    source="adzuna",
                    company=company,
                    company_domain=self.extract_company_domain(apply_url),
                    title=title,
                    location=location,
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html=description_text,
                    description_text=description_text,
                    posted_at=r.get("created"),
                )
            )

        return postings, etag
