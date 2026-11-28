import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.database import get_db, init_db
from app.main import app


@pytest_asyncio.fixture(autouse=True)
async def setup_test_db():
    await init_db()
    yield


@pytest.mark.asyncio
async def test_health_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert data["db"] == "ok"
        assert data["sources_enabled"] > 0


@pytest.mark.asyncio
async def test_list_sources():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/sources")
        assert res.status_code == 200
        data = res.json()
        assert len(data) >= 15
        adapters = {s["adapter"] for s in data}
        assert "greenhouse" in adapters
        assert "ashby" in adapters
        assert "hackernews" in adapters


@pytest.mark.asyncio
async def test_job_crud_and_patch():
    # Insert a test job into DB directly
    async with get_db() as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO jobs (
                dedup_key, fuzzy_key, external_id, source, company, company_domain,
                title, location, region, is_remote, level, tracks_json, eligibility_tags_json,
                relevance_score, stipend_or_salary, apply_url, description_text,
                contacts_json, has_contact, is_saved, is_applied, posted_at, discovered_at
            ) VALUES (
                'test:123', 'testfuzzy', '123', 'ashby', 'PerplexityTestCompany', 'perplexity.ai',
                'AI Research Intern Test', 'Bengaluru, India', 'india', 0, 'intern', '["ai-ml"]', '["Intern", "India"]',
                85, '₹50,000/mo', 'https://jobs.ashbyhq.com/perplexity/123', 'Working on LLM agents.',
                '[{"type": "email", "value": "careers@perplexity.ai", "source": "posting_body", "confidence": "high"}]',
                1, 0, 0, '2026-11-28T00:00:00Z', '2099-12-31T23:59:59Z'
            )
            """
        )
        await db.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. List jobs with q search
        res = await client.get("/api/jobs?q=PerplexityTestCompany")
        assert res.status_code == 200
        data = res.json()
        assert data["total"] >= 1
        job = next(j for j in data["items"] if j["external_id"] == "123")
        assert job["company"] == "PerplexityTestCompany"
        assert job["region"] == "india"
        assert job["stipend_or_salary"] == "₹50,000/mo"
        assert job["has_contact"] is True
        assert len(job["contacts"]) == 1
        assert job["contacts"][0]["value"] == "careers@perplexity.ai"

        job_id = job["id"]

        # 2. Get job detail
        detail_res = await client.get(f"/api/jobs/{job_id}")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["description_text"] == "Working on LLM agents."
        assert detail["is_saved"] is False

        # 3. Patch job saved status
        patch_res = await client.patch(f"/api/jobs/{job_id}", json={"is_saved": True})
        assert patch_res.status_code == 200
        assert patch_res.json()["is_saved"] is True

        # 4. Search via region filter
        reg_res = await client.get("/api/jobs?region=india")
        assert reg_res.status_code == 200
        assert any(j["id"] == job_id for j in reg_res.json()["items"])
