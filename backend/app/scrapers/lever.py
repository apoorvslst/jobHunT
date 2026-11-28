from datetime import datetime, timezone
import hashlib
import logging
import httpx

from app.models import RawJobPosting
from app.scrapers.base import BaseScraper

logger = logging.getLogger("jobh.lever")


class LeverScraper(BaseScraper):
    """Adapter for Lever public postings API: https://api.lever.co/v0/postings/{identifier}?mode=json"""

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        url = f"https://api.lever.co/v0/postings/{identifier}?mode=json"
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
        if not isinstance(data, list):
            return [], etag

        postings: list[RawJobPosting] = []
        company_display = identifier.capitalize()

        for j in data:
            job_id = str(j.get("id"))
            title = (j.get("text") or "").strip()
            cats = j.get("categories") or {}
            location = cats.get("location") or "Unspecified"
            workplace_type = (j.get("workplaceType") or "").lower()
            is_remote = (
                workplace_type == "remote"
                or "remote" in location.lower()
                or "remote" in title.lower()
            )

            apply_url = j.get("applyUrl") or j.get("hostedUrl") or f"https://jobs.lever.co/{identifier}/{job_id}"

            # Assemble description sections
            desc_parts = [j.get("description", "")]
            for lst in j.get("lists", []):
                lst_text = lst.get("text", "")
                lst_content = lst.get("content", "")
                desc_parts.append(f"<h3>{lst_text}</h3>\n{lst_content}")
            if j.get("additional"):
                desc_parts.append(j.get("additional", ""))

            full_html = "\n\n".join(filter(None, desc_parts))
            description_text = self.clean_html_to_text(full_html)

            # Lever createdAt is in epoch milliseconds
            posted_at_iso = None
            if j.get("createdAt"):
                try:
                    dt = datetime.fromtimestamp(j["createdAt"] / 1000.0, tz=timezone.utc)
                    posted_at_iso = dt.isoformat()
                except Exception:
                    pass

            postings.append(
                RawJobPosting(
                    external_id=job_id,
                    source="lever",
                    company=company_display,
                    company_domain=self.extract_company_domain(apply_url),
                    title=title,
                    location=location,
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html=full_html,
                    description_text=description_text,
                    posted_at=posted_at_iso,
                )
            )

        return postings, etag
