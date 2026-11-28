"""
Universal Gemini & Playwright Chromium Job Scraper.

Fetches any job portal URL:
1. First attempts fast HTTPX fetch with browser headers.
2. If the page is a JavaScript SPA (React/Vue/Next.js root) or sparse,
   it seamlessly renders the DOM using headless Chromium (Playwright).
3. Cleans the rendered HTML and sends it to Gemini 1.5 Flash for structured extraction.
4. Returns a list of RawJobPosting objects ready for the poller pipeline.
"""

import hashlib
import json
import logging
import re
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import settings
from app.database import get_db
from app.models import RawJobPosting
from app.scrapers.base import BaseScraper

logger = logging.getLogger("jobh.gemini_universal")

GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/"
    "models/gemini-1.5-flash:generateContent"
)

EXTRACTION_SYSTEM_PROMPT = """You are a specialized job and internship listing extractor.
You will receive the text content scraped from a job portal, career page, or student hiring board.
Your task is to extract ALL individual job, internship, and trainee postings visible on the page into a clean JSON array.

For each job posting, extract these exact fields:
- "title" (string): Exact job title (e.g. "Software Engineer Intern", "Graduate SDE", "Backend Engineer")
- "company" (string): Company or organization name
- "location" (string): City, state, or "Remote"
- "is_remote" (boolean): true if remote/work-from-home/hybrid is mentioned
- "apply_url" (string): The direct application link or posting URL (full absolute URL).
- "stipend_or_salary" (string or null): Monthly stipend or annual salary if mentioned (e.g. "₹45,000/month", "$3,000/mo"). null if not stated.
- "level" (string): "intern", "fresher", or "experienced".
  * "intern" = internship, student, trainee, co-op, summer intern, 3rd/4th year student
  * "fresher" = 0-1 years exp, new grad, graduate engineer trainee (GET), associate, entry-level, junior
  * "experienced" = 2+ years exp, senior, lead, principal, staff
- "batch_eligibility" (string or null): E.g. "2026 Batch", "2027 Batch", "Class of 2026/2027" if stated, else null.
- "description_snippet" (string): 2-3 sentences summarizing the role, core tech stack, and responsibilities.
- "posted_date" (string or null): Posting date in ISO format (YYYY-MM-DD) if available, else null.

CRITICAL RULES:
1. Return ONLY a valid JSON array of objects. No markdown formatting, no commentary.
2. If no jobs are found on the page, return an empty array: []
3. Focus on tech, software, AI/ML, web, data, and engineering opportunities.
4. Extract ALL visible student/entry-level postings without skipping.
5. Do NOT hallucinate. Only extract jobs actually present in the text."""

MAX_PAGE_TEXT_CHARS = 28000


class GeminiUniversalScraper(BaseScraper):
    """Universal scraper supporting fast HTTPX and Playwright Chromium rendering."""

    async def get_gemini_api_key(self) -> str:
        """Fetch API key from settings (.env) or database fallback."""
        if settings.gemini_api_key:
            return settings.gemini_api_key.strip()
        try:
            async with get_db() as db:
                async with db.execute(
                    "SELECT gemini_api_key FROM user_email_settings WHERE id = 1"
                ) as cursor:
                    row = await cursor.fetchone()
                    if row and row["gemini_api_key"]:
                        return row["gemini_api_key"].strip()
        except Exception:
            pass
        return ""

    async def _render_with_chromium(self, url: str) -> str | None:
        """Render client-side JavaScript applications using Playwright Chromium with anti-detection stealth."""
        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    channel="chrome",
                    headless=settings.crawler_headless,
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-gpu",
                        "--blink-settings=imagesEnabled=false",
                    ],
                )
                try:
                    context = await browser.new_context(
                        user_agent=(
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/124.0.0.0 Safari/537.36"
                        ),
                        viewport={"width": 1280, "height": 800},
                    )
                    # Stealth: Remove navigator.webdriver flag checked by Cloudflare / anti-bots
                    await context.add_init_script("""
                        Object.defineProperty(navigator, 'webdriver', {
                            get: () => undefined
                        });
                    """)
                    page = await context.new_page()
                    # Wait for network idle or load
                    await page.goto(url, wait_until="domcontentloaded", timeout=20000)
                    try:
                        await page.wait_for_load_state("networkidle", timeout=5000)
                    except Exception:
                        pass
                    # Auto-scroll once to trigger infinite scroll / lazy-loaded jobs
                    try:
                        await page.evaluate("window.scrollBy(0, 800)")
                    except Exception:
                        pass
                    content = await page.content()
                    return content
                finally:
                    await browser.close()
        except Exception as e:
            logger.info("Chromium rendering not available for %s: %s", url, e)
            return None

    def _is_spa_shell(self, html_str: str, text: str) -> bool:
        """Detect if page is an unrendered JavaScript single-page application shell."""
        if len(text.strip()) < 250:
            return True
        lower = html_str.lower()
        if (
            '<div id="root"></div>' in lower
            or '<div id="__next"></div>' in lower
            or '<div id="app"></div>' in lower
            or "you need to enable javascript to run this app" in lower
        ):
            return True
        return False

    async def fetch_jobs(
        self, identifier: str, last_etag: str | None = None
    ) -> tuple[list[RawJobPosting], str | None]:
        url = identifier.strip()
        if not url.startswith("http"):
            url = f"https://{url}"

        api_key = await self.get_gemini_api_key()
        if not api_key:
            logger.warning("No Gemini API key available for universal scraper (%s)", url)
            return [], last_etag

        client = await self.get_client()

        # 1. robots.txt check
        if not await self._is_allowed_by_robots(url, client):
            logger.info("Blocked by robots.txt: %s", url)
            return [], last_etag

        # 2. Fetch via fast HTTPX
        raw_html = ""
        try:
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36 jobh-bot/1.0"
                ),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            }
            res = await client.get(url, headers=headers, timeout=15.0)
            if res.status_code == 200:
                raw_html = res.text
            else:
                logger.warning("HTTP %d fetching %s with httpx", res.status_code, url)
        except Exception as e:
            logger.info("HTTPX initial fetch failed for %s (%s); will attempt Chromium", url, e)

        # 3. Clean and check if JavaScript rendering is needed
        page_text = self._clean_html_for_extraction(raw_html, url) if raw_html else ""

        # If HTTPX failed or returned an empty SPA skeleton, launch Playwright Chromium!
        if not raw_html or self._is_spa_shell(raw_html, page_text):
            logger.info("Rendering %s via Playwright Chromium (JavaScript SPA detected)...", url)
            rendered = await self._render_with_chromium(url)
            if rendered:
                raw_html = rendered
                page_text = self._clean_html_for_extraction(raw_html, url)

        if len(page_text.strip()) < 100:
            logger.info("Page text too short after cleaning: %s", url)
            return [], last_etag

        # 4. Content hash check for change detection
        content_hash = f"hash:{hashlib.md5(page_text.encode('utf-8')).hexdigest()}"
        if content_hash == last_etag:
            return [], last_etag

        # 5. Extract postings using Gemini 1.5 Flash
        extracted = await self._call_gemini(api_key, page_text, url, client)
        if not extracted:
            return [], content_hash

        # 6. Parse into RawJobPosting objects
        base_domain = urlparse(url).netloc
        postings: list[RawJobPosting] = []

        for job in extracted:
            title = (job.get("title") or "").strip()
            company = (job.get("company") or "").strip()
            level = (job.get("level") or "intern").lower()

            # Discard senior / experienced roles
            if level == "experienced":
                continue
            if not title or not company:
                continue

            apply_url = (job.get("apply_url") or "").strip()
            if apply_url and not apply_url.startswith("http"):
                apply_url = urljoin(url, apply_url)
            if not apply_url:
                apply_url = url

            location = (job.get("location") or "Unspecified").strip()
            is_remote = bool(job.get("is_remote", False))
            description = (job.get("description_snippet") or "").strip()

            ext_id = hashlib.sha256(
                f"{url}:{company.lower()}:{title.lower()}".encode("utf-8")
            ).hexdigest()[:16]

            postings.append(
                RawJobPosting(
                    external_id=ext_id,
                    source="gemini",
                    company=company,
                    company_domain=self.extract_company_domain(apply_url) or base_domain,
                    title=title,
                    location=location,
                    is_remote=is_remote,
                    apply_url=apply_url,
                    description_html="",
                    description_text=description,
                    posted_at=job.get("posted_date"),
                )
            )

        logger.info("Gemini extracted %d eligible student roles from %s", len(postings), url)
        return postings, content_hash

    def _clean_html_for_extraction(self, html_str: str, base_url: str) -> str:
        """Strip boilerplate elements and preserve anchor links."""
        try:
            soup = BeautifulSoup(html_str, "lxml")
        except Exception:
            soup = BeautifulSoup(html_str, "html.parser")

        for tag_name in ["script", "style", "noscript", "nav", "footer", "header", "aside", "svg", "form"]:
            for el in soup.find_all(tag_name):
                el.decompose()

        main = (
            soup.find("main")
            or soup.find(attrs={"role": "main"})
            or soup.find("div", class_=re.compile(r"job|listing|position|career|opening|vacancy", re.I))
            or soup.body
            or soup
        )

        for a_tag in main.find_all("a", href=True):
            href = a_tag["href"]
            if not href.startswith("http"):
                href = urljoin(base_url, href)
            link_text = a_tag.get_text(strip=True)
            if link_text and href:
                a_tag.replace_with(f"{link_text} [{href}]")

        text = main.get_text(separator="\n", strip=True)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text[:MAX_PAGE_TEXT_CHARS]

    async def _call_gemini(
        self, api_key: str, page_text: str, source_url: str, client: httpx.AsyncClient
    ) -> list[dict] | None:
        user_prompt = (
            f"Source URL: {source_url}\n\n"
            f"---PAGE CONTENT START---\n{page_text}\n---PAGE CONTENT END---\n\n"
            "Extract all student/fresher/intern job postings as a JSON array matching the schema."
        )

        payload = {
            "system_instruction": {
                "parts": [{"text": EXTRACTION_SYSTEM_PROMPT}]
            },
            "contents": [
                {"parts": [{"text": user_prompt}]}
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.1,
                "maxOutputTokens": 8192,
            },
        }

        try:
            resp = await client.post(
                f"{GEMINI_API_URL}?key={api_key}",
                json=payload,
                timeout=30.0,
            )
            if resp.status_code != 200:
                logger.error("Gemini API error %d: %s", resp.status_code, resp.text[:300])
                return None

            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                return None
            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                return None
            text_out = parts[0].get("text", "[]")
            jobs = json.loads(text_out)
            if isinstance(jobs, list):
                return jobs
            return None
        except Exception as e:
            logger.error("Gemini extraction failed: %s", e)
            return None

    async def _is_allowed_by_robots(self, url: str, client: httpx.AsyncClient) -> bool:
        """Check robots.txt for explicit Disallow matching."""
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        try:
            resp = await client.get(robots_url, timeout=5.0)
            if resp.status_code != 200:
                return True
            path = parsed.path or "/"
            lines = resp.text.lower().splitlines()
            in_our_section = False
            for line in lines:
                line = line.strip()
                if line.startswith("user-agent:"):
                    agent = line.split(":", 1)[1].strip()
                    in_our_section = agent in ("*", "jobh", "jobh-bot")
                elif in_our_section and line.startswith("disallow:"):
                    disallowed = line.split(":", 1)[1].strip()
                    if disallowed and path.startswith(disallowed):
                        return False
            return True
        except Exception:
            return True
