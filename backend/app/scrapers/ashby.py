import hashlib
import logging
import httpx

from app.models import RawJobPosting
from app.scrapers.base import BaseScraper

logger = logging.getLogger("jobh.ashby")


class AshbyScraper(BaseScraper):
    """Adapter for Ashby public posting API: https://api.ashbyhq.com/posting-api/job-board/{identifier}"""

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        url = f"https://api.ashbyhq.com/posting-api/job-board/{identifier}"
        client = await self.get_client()

        headers = {}
        if last_etag and not last_etag.startswith("hash:"):
            headers["If-None-Match"] = last_etag

        res = await client.get(url, headers=headers)
        if res.status_code == 304:
            return [], last_etag
        if res.status_code != 200:
            res.raise_for_status()

        etag = res.headers.get("etag") or f"hash:{hashlib.md5(res.content).hexdigest()}"
        if etag == last_etag:
            return [], last_etag

        data = res.json()
        jobs_list = data.get("jobs", [])
        postings: list[RawJobPosting] = []

        company_display = identifier.capitalize()

        for j in jobs_list:
            job_id = str(j.get("id"))
            title = (j.get("title") or "").strip()
            location = j.get("location") or "Unspecified"
            is_remote = bool(j.get("isRemote", False)) or "remote" in location.lower()
            apply_url = j.get("jobUrl") or j.get("applyUrl") or f"https://jobs.ashbyhq.com/{identifier}/{job_id}"

            description_html = j.get("descriptionHtml") or ""
            description_text = j.get("descriptionPlain") or self.clean_html_to_text(description_html)

            postings.append(
                RawJobPosting(
                    external_id=job_id,
                    source="ashby",
                    company=company_display,
                    company_domain=self.extract_company_domain(apply_url),
                    title=title,
                    location=location,
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html=description_html,
                    description_text=description_text,
                    posted_at=j.get("publishedAt"),
                )
            )

        return postings, etag
