import hashlib
import json
import logging
import re
import httpx

from app.config import settings
from app.models import RawJobPosting
from app.scrapers.base import BaseScraper

logger = logging.getLogger("jobh.github_watch")


class GitHubWatchScraper(BaseScraper):
    """Adapter for raw GitHub repository intern lists (.json or markdown table)."""

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        url = identifier
        client = await self.get_client()

        headers = {}
        if last_etag and not last_etag.startswith("hash:"):
            headers["If-None-Match"] = last_etag
        if settings.github_token:
            headers["Authorization"] = f"Bearer {settings.github_token}"

        res = await client.get(url, headers=headers)
        if res.status_code == 304:
            return [], last_etag
        if res.status_code != 200:
            res.raise_for_status()

        etag = res.headers.get("etag") or f"hash:{hashlib.md5(res.content).hexdigest()}"
        if etag == last_etag:
            return [], last_etag

        postings: list[RawJobPosting] = []

        # Check if raw JSON (e.g. listings.json from SimplifyJobs format)
        if url.endswith(".json") or res.text.strip().startswith("["):
            try:
                data = res.json()
                if isinstance(data, list):
                    for idx, item in enumerate(data):
                        # Filter out inactive/invisible postings if indicated
                        if item.get("active") is False or item.get("is_visible") is False:
                            continue

                        title = item.get("title") or item.get("role") or ""
                        company = item.get("company_name") or item.get("company") or "Tech Startup"
                        locations_val = item.get("locations") or item.get("location") or "Unspecified"
                        location = ", ".join(locations_val) if isinstance(locations_val, list) else str(locations_val)
                        apply_url = item.get("url") or item.get("application_url") or ""
                        if not apply_url or not title:
                            continue

                        # Filter out notoriously broken/bot-blocking URLs (Workday, iCIMS redirect walls)
                        if any(b in apply_url.lower() for b in ["myworkdayjobs.com", "icims.com", "taleo.net"]):
                            continue

                        item_id = str(item.get("id") or f"{company}-{title}-{idx}")
                        is_remote = "remote" in location.lower() or "remote" in title.lower()

                        postings.append(
                            RawJobPosting(
                                external_id=item_id,
                                source="github",
                                company=company,
                                company_domain=self.extract_company_domain(apply_url),
                                title=title,
                                location=location,
                                is_remote=is_remote,
                                apply_url=apply_url,
                                description_html=f"<p>{company} is hiring for {title} in {location}.</p>",
                                description_text=f"{company} - {title} ({location})",
                                posted_at=item.get("date_posted"),
                            )
                        )
                    return postings, etag
            except Exception as e:
                logger.warning("Failed parsing GitHub JSON list: %s", e)

        # Markdown pipe table parser (| Company | Role | Location | Application | Date |)
        lines = res.text.splitlines()
        for idx, line in enumerate(lines):
            line = line.strip()
            if not line.startswith("|") or not line.endswith("|"):
                continue
            cols = [c.strip() for c in line.split("|")[1:-1]]
            if len(cols) < 4:
                continue

            # Skip header or divider rows
            if "---" in cols[0] or "company" in cols[0].lower():
                continue

            company_raw = cols[0]
            # Strip markdown links e.g. [Company](link) -> Company
            company_match = re.search(r"\[([^\]]+)\]", company_raw)
            company = company_match.group(1) if company_match else re.sub(r"<[^>]+>", "", company_raw).strip()

            title = cols[1]
            location = cols[2] if len(cols) > 2 else "Unspecified"

            # Extract application URL from 4th column
            apply_col = cols[3]
            url_match = re.search(r'href="([^"]+)"', apply_col) or re.search(r'\((https?://[^\)]+)\)', apply_col)
            apply_url = url_match.group(1) if url_match else ""

            if not apply_url:
                continue

            # Filter out notoriously broken/bot-blocking URLs (Workday, iCIMS redirect walls)
            if any(b in apply_url.lower() for b in ["myworkdayjobs.com", "icims.com", "taleo.net"]):
                continue

            is_remote = "remote" in location.lower() or "remote" in title.lower()
            job_id = f"gh-{hashlib.md5(f'{company}-{title}-{apply_url}'.encode()).hexdigest()[:12]}"

            postings.append(
                RawJobPosting(
                    external_id=job_id,
                    source="github",
                    company=company,
                    company_domain=self.extract_company_domain(apply_url),
                    title=title,
                    location=location,
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html=f"<p>{company} {title} at {location}</p>",
                    description_text=f"{company} - {title} ({location})",
                )
            )

        return postings, etag
