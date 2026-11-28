import hashlib
import logging
import httpx

from app.models import RawJobPosting
from app.scrapers.base import BaseScraper
from app.services.classifier import SENIOR_TITLE_RE, NON_TECH_RE

logger = logging.getLogger("jobh.smartrecruiters")


class SmartRecruitersScraper(BaseScraper):
    """Adapter for SmartRecruiters public posting API: https://api.smartrecruiters.com/v1/companies/{identifier}/postings"""

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        url = f"https://api.smartrecruiters.com/v1/companies/{identifier}/postings?limit=100"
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
        items = data.get("content", [])
        postings: list[RawJobPosting] = []
        company_display = identifier.capitalize()

        for it in items:
            title = (it.get("name") or "").strip()
            # Pre-filter out senior or non-tech titles before doing second network request
            if SENIOR_TITLE_RE.search(title) or NON_TECH_RE.search(title):
                continue

            posting_id = str(it.get("id"))
            loc = it.get("location") or {}
            city = loc.get("city") or ""
            country = loc.get("country") or ""
            location = f"{city}, {country}".strip(", ") or "Unspecified"
            is_remote = bool(loc.get("remote", False)) or "remote" in location.lower()
            apply_url = f"https://jobs.smartrecruiters.com/{identifier}/{posting_id}"

            # Fetch detailed posting text
            detail_url = f"https://api.smartrecruiters.com/v1/companies/{identifier}/postings/{posting_id}"
            try:
                d_res = await client.get(detail_url)
                if d_res.status_code == 200:
                    d_data = d_res.json()
                    job_ad = d_data.get("jobAd") or {}
                    sections = job_ad.get("sections") or {}
                    job_desc = (sections.get("jobDescription") or {}).get("text", "")
                    qual = (sections.get("qualifications") or {}).get("text", "")
                    add_info = (sections.get("additionalInformation") or {}).get("text", "")
                    full_html = f"{job_desc}\n\n{qual}\n\n{add_info}"
                    description_text = self.clean_html_to_text(full_html)
                else:
                    full_html = ""
                    description_text = ""
            except Exception:
                full_html = ""
                description_text = ""

            postings.append(
                RawJobPosting(
                    external_id=posting_id,
                    source="smartrecruiters",
                    company=company_display,
                    company_domain=self.extract_company_domain(apply_url),
                    title=title,
                    location=location,
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html=full_html,
                    description_text=description_text,
                    posted_at=it.get("releasedDate"),
                )
            )

        return postings, etag
