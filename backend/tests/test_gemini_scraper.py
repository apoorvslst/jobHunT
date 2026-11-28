import json
import pytest
import pytest_asyncio
import httpx
from unittest.mock import AsyncMock, patch

from app.database import init_db
from app.scrapers.gemini_universal import GeminiUniversalScraper


@pytest_asyncio.fixture(autouse=True)
async def setup_test_db():
    await init_db()
    yield


@pytest.mark.asyncio
async def test_html_cleaning_and_link_preservation():
    scraper = GeminiUniversalScraper()
    raw_html = """
    <html>
      <head><title>Job Portal</title><style>.hidden { display: none; }</style></head>
      <body>
        <nav><a href="/home">Home</a></nav>
        <main>
          <h1>Open Engineering Roles</h1>
          <div class="job-card">
            <h2>Backend Developer Intern</h2>
            <p>We are looking for Python and FastAPI developers.</p>
            <a href="/jobs/123/apply">Apply Now</a>
          </div>
        </main>
        <footer><p>Copyright 2026</p></footer>
      </body>
    </html>
    """
    cleaned = scraper._clean_html_for_extraction(raw_html, "https://example.com/jobs")
    assert "Backend Developer Intern" in cleaned
    assert "https://example.com/jobs/123/apply" in cleaned
    assert "Copyright 2026" not in cleaned
    assert ".hidden" not in cleaned


@pytest.mark.asyncio
async def test_robots_txt_checking():
    scraper = GeminiUniversalScraper()
    mock_client = AsyncMock(spec=httpx.AsyncClient)

    # Allowed case: 404 on robots.txt
    mock_client.get.return_value = httpx.Response(404)
    allowed = await scraper._is_allowed_by_robots("https://example.com/careers", mock_client)
    assert allowed is True

    # Disallowed case
    robots_text = "User-agent: *\nDisallow: /admin\nDisallow: /private-jobs\n"
    mock_client.get.return_value = httpx.Response(200, text=robots_text)
    disallowed = await scraper._is_allowed_by_robots("https://example.com/private-jobs/1", mock_client)
    assert disallowed is False

    allowed_path = await scraper._is_allowed_by_robots("https://example.com/careers/openings", mock_client)
    assert allowed_path is True


@pytest.mark.asyncio
async def test_gemini_universal_scraper_extraction():
    scraper = GeminiUniversalScraper()

    mock_gemini_response = [
        {
            "title": "Software Engineering Intern - 2027",
            "company": "NextGen AI",
            "location": "Bengaluru, India",
            "is_remote": False,
            "apply_url": "https://nextgen.ai/careers/intern-2027",
            "stipend_or_salary": "₹50,000/month",
            "level": "intern",
            "batch_eligibility": "2027 Batch",
            "description_snippet": "Build scalable distributed microservices in Go and Python.",
            "posted_date": "2026-11-28",
        },
        {
            "title": "Staff Infrastructure Architect",
            "company": "NextGen AI",
            "location": "Remote",
            "is_remote": True,
            "apply_url": "https://nextgen.ai/careers/staff-infra",
            "stipend_or_salary": "$180,000/year",
            "level": "experienced",
            "description_snippet": "10+ years experience in Kubernetes and cloud architecture.",
        },
    ]

    mock_page_html = """
    <html>
      <body>
        <main>
          <h1>Careers at NextGen AI</h1>
          <div>
            <h3>Software Engineering Intern - 2027</h3>
            <p>Build scalable distributed microservices in Go and Python. ₹50,000/month.</p>
            <a href="https://nextgen.ai/careers/intern-2027">Apply Here</a>
          </div>
        </main>
      </body>
    </html>
    """

    with patch.object(scraper, "get_gemini_api_key", return_value="dummy_api_key"), \
         patch.object(scraper, "_is_allowed_by_robots", return_value=True), \
         patch.object(scraper, "_call_gemini", return_value=mock_gemini_response):

        mock_client = AsyncMock(spec=httpx.AsyncClient)
        mock_client.get.return_value = httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=mock_page_html.encode("utf-8"),
        )
        with patch.object(scraper, "get_client", return_value=mock_client):
            postings, etag = await scraper.fetch_jobs("https://nextgen.ai/careers")

            assert len(postings) == 1
            posting = postings[0]
            assert posting.title == "Software Engineering Intern - 2027"
            assert posting.company == "NextGen AI"
            assert posting.location == "Bengaluru, India"
            assert posting.apply_url == "https://nextgen.ai/careers/intern-2027"
            assert posting.source == "gemini"
            assert etag is not None
            assert etag.startswith("hash:")
