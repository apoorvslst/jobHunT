import html
import logging
import re
from urllib.parse import urlparse
from bs4 import BeautifulSoup
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.models import RawJobPosting

logger = logging.getLogger("jobh.scraper")


class BaseScraper:
    """Base class for all job board scrapers and public API adapters."""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def get_client(self) -> httpx.AsyncClient:
        if self._client and not self._client.is_closed:
            return self._client
        return httpx.AsyncClient(
            timeout=15.0,
            follow_redirects=True,
            headers={
                "User-Agent": "jobh-aggregator/1.0 (+https://github.com/apoorv/jobh; student career aggregator)"
            },
        )

    def clean_html_to_text(self, html_str: str) -> str:
        """Converts raw HTML into clean readable text preserving paragraphs."""
        if not html_str:
            return ""
        unescaped = html.unescape(html_str)
        try:
            soup = BeautifulSoup(unescaped, "lxml")
            for elem in soup(["script", "style", "noscript"]):
                elem.decompose()
            text = soup.get_text(separator="\n", strip=True)
            # Normalize repeated newlines
            text = re.sub(r"\n{3,}", "\n\n", text)
            return text.strip()
        except Exception:
            clean = re.sub(r"<[^>]+>", " ", unescaped)
            return re.sub(r"\s+", " ", clean).strip()

    ATS_DOMAINS = {
        "lever.co", "greenhouse.io", "ashbyhq.com", "myworkdayjobs.com", "workday.com",
        "icims.com", "smartrecruiters.com", "workable.com", "jobvite.com", "bamboohr.com",
        "recruitee.com", "ycombinator.com", "taleo.net", "successfactors.com", "brassring.com",
        "rippling-ats.com", "personio.de", "pinpointhq.com", "breezy.hr", "freshteam.com",
        "github.com", "notion.site", "linkedin.com", "indeed.com", "naukri.com", "glassdoor.com",
    }

    def extract_company_domain(self, url: str) -> str | None:
        """Extracts the registered company domain from an application or website URL, rejecting ATS platforms."""
        if not url:
            return None
        try:
            parsed = urlparse(url)
            netloc = parsed.netloc.lower()
            if netloc.startswith("www."):
                netloc = netloc[4:]
            parts = netloc.split(".")
            root_domain = ".".join(parts[-2:]) if len(parts) >= 2 else netloc
            if root_domain in self.ATS_DOMAINS or any(netloc.endswith(f".{ats}") for ats in self.ATS_DOMAINS):
                return None
            return root_domain
        except Exception:
            return None

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((httpx.ConnectError, httpx.ReadTimeout)),
        reraise=True,
    )
    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        """Fetch jobs for this source.

        Returns (list of raw postings, updated etag / hash).
        """
        raise NotImplementedError
