import hashlib
import logging
import feedparser
import httpx

from app.models import RawJobPosting
from app.scrapers.base import BaseScraper

logger = logging.getLogger("jobh.rss")


class RssScraper(BaseScraper):
    """Adapter for career RSS and Atom feeds (e.g. Remotive, WeWorkRemotely, Substack, etc.)."""

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        url = identifier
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

        feed = feedparser.parse(res.text)
        postings: list[RawJobPosting] = []

        feed_title = feed.feed.get("title", "Remote RSS")

        for entry in feed.entries:
            entry_id = str(entry.get("id") or entry.get("link") or "")
            if not entry_id:
                continue

            title = (entry.get("title") or "").strip()
            # Often RSS entries are formatted "Company: Title" or "Title at Company"
            company = feed_title
            if ":" in title:
                parts = title.split(":", 1)
                company = parts[0].strip()
                title = parts[1].strip()
            elif " at " in title:
                parts = title.split(" at ", 1)
                title = parts[0].strip()
                company = parts[1].strip()

            raw_desc = (
                entry.get("summary")
                or (entry.get("content") or [{}])[0].get("value", "")
                or entry.get("description")
                or ""
            )
            description_text = self.clean_html_to_text(raw_desc)
            apply_url = entry.get("link") or ""
            is_remote = "remote" in url.lower() or "remote" in title.lower() or "remote" in description_text.lower()

            postings.append(
                RawJobPosting(
                    external_id=entry_id,
                    source="rss",
                    company=company,
                    company_domain=self.extract_company_domain(apply_url),
                    title=title,
                    location="Remote" if is_remote else "Unspecified",
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html=raw_desc,
                    description_text=description_text,
                    posted_at=entry.get("published"),
                )
            )

        return postings, etag
