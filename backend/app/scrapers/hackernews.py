from datetime import datetime, timezone
import hashlib
import logging
import re
from urllib.parse import quote_plus
import httpx

from app.models import RawJobPosting
from app.scrapers.base import BaseScraper

logger = logging.getLogger("jobh.hackernews")


class HackerNewsScraper(BaseScraper):
    """Adapter for Hacker News Algolia API to capture direct founder & recruiter postings."""

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        client = await self.get_client()
        query = quote_plus(identifier)
        url = f"https://hn.algolia.com/api/v1/search_by_date?tags=comment&query={query}&hitsPerPage=40"

        res = await client.get(url)
        if res.status_code != 200:
            res.raise_for_status()

        etag = f"hash:{hashlib.md5(res.content).hexdigest()}"
        if etag == last_etag:
            return [], last_etag

        data = res.json()
        hits = data.get("hits", [])
        postings: list[RawJobPosting] = []

        for h in hits:
            obj_id = str(h.get("objectID"))
            raw_html = h.get("comment_text") or ""
            if not raw_html:
                continue

            text = self.clean_html_to_text(raw_html)
            lines = [line.strip() for line in text.split("\n") if line.strip()]
            if not lines:
                continue

            first_line = lines[0]
            # HN "Who is hiring?" usually uses pipe format: Company | Role | Location | Remote | Info
            company = "HN Startup"
            title = first_line
            location = "Remote / Unspecified"

            if "|" in first_line:
                parts = [p.strip() for p in first_line.split("|")]
                if len(parts) >= 2:
                    company = parts[0][:40]
                    title = parts[1][:60]
                if len(parts) >= 3:
                    location = parts[2][:40]
            else:
                # If first line is a title or company
                first_split = first_line.split(" - ")
                if len(first_split) >= 2:
                    company = first_split[0][:40]
                    title = first_split[1][:60]

            is_remote = "remote" in text.lower() or "remote" in location.lower()
            hn_url = f"https://news.ycombinator.com/item?id={obj_id}"

            # Look for external apply or company URL in the comment text
            url_match = re.search(r"https?://[^\s<>'\"]+", text)
            apply_url = hn_url
            if url_match:
                candidate_url = url_match.group(0)
                if "news.ycombinator.com" not in candidate_url:
                    apply_url = candidate_url

            postings.append(
                RawJobPosting(
                    external_id=obj_id,
                    source="hackernews",
                    company=company,
                    company_domain=self.extract_company_domain(apply_url),
                    title=title,
                    location=location,
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html=raw_html,
                    description_text=text,
                    posted_at=h.get("created_at"),
                )
            )

        return postings, etag
