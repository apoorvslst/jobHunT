import hashlib
import html
import logging
import httpx

from app.models import RawJobPosting
from app.scrapers.base import BaseScraper

logger = logging.getLogger("jobh.greenhouse")


class GreenhouseScraper(BaseScraper):
    """Adapter for Greenhouse public board API: https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"""

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        url = f"https://boards-api.greenhouse.io/v1/boards/{identifier}/jobs?content=true"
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
            loc_data = j.get("location") or {}
            location = loc_data.get("name") or "Unspecified"
            apply_url = j.get("absolute_url") or f"https://boards.greenhouse.io/{identifier}/jobs/{job_id}"

            # Greenhouse nests HTML inside 'content', which is often double-escaped
            raw_html = j.get("content") or ""
            unescaped_html = html.unescape(raw_html)
            description_text = self.clean_html_to_text(unescaped_html)

            is_remote = (
                "remote" in location.lower()
                or "remote" in title.lower()
                or "anywhere" in location.lower()
            )

            postings.append(
                RawJobPosting(
                    external_id=job_id,
                    source="greenhouse",
                    company=company_display,
                    company_domain=self.extract_company_domain(apply_url),
                    title=title,
                    location=location,
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html=unescaped_html,
                    description_text=description_text,
                    posted_at=j.get("updated_at"),
                )
            )

        return postings, etag
