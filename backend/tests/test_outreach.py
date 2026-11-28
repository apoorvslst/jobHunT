import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.database import get_db, init_db
from app.main import app
from app.services.contact_finder import clean_name, find_recruiter_contacts, resolve_company_domain


@pytest_asyncio.fixture(autouse=True)
async def setup_test_db():
    await init_db()
    yield


@pytest.mark.asyncio
async def test_clean_name_and_resolve_domain():
    first, last = clean_name("Ananya Roy")
    assert first == "ananya"
    assert last == "roy"

    single_first, single_last = clean_name("Kunal")
    assert single_first == "kunal"
    assert single_last == ""

    # Test LinkedIn style suffixes and parentheticals
    f, l = clean_name("Priya Sharma (She/Her)")
    assert f == "priya"
    assert l == "sharma"

    f2, l2 = clean_name("Rahul Verma | Campus Recruiter at Swiggy")
    assert f2 == "rahul"
    assert l2 == "verma"

    f3, l3 = clean_name("Dr. Vikram Seth, Talent Lead")
    assert f3 == "vikram"
    assert l3 == "seth"

    domain = await resolve_company_domain("meesho")
    assert domain == "meesho.com"

    # Fuzzy typo tolerance: "mesho" must resolve to meesho.com, NEVER lever.co
    typo_domain = await resolve_company_domain("mesho")
    assert typo_domain == "meesho.com"

    # ATS link input must resolve to company domain, NEVER lever.co
    lever_domain = await resolve_company_domain("https://jobs.lever.co/meesho/apply")
    assert lever_domain == "meesho.com"

    cred_domain = await resolve_company_domain("cred")
    assert cred_domain == "cred.club"


@pytest.mark.asyncio
async def test_find_recruiter_contacts():
    result = await find_recruiter_contacts(name="Arshia Verma", company="mesho")
    assert result.domain == "meesho.com"
    assert "lever.co" not in result.domain
    assert len(result.predicted_emails) > 0

    emails = [pe.email for pe in result.predicted_emails]
    assert "arshia.verma@meesho.com" in emails
    assert "arshia@meesho.com" in emails
    assert not any("lever.co" in e for e in emails)


@pytest.mark.asyncio
async def test_outreach_api_endpoints():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # 1. Test templates
        resp = await ac.get("/api/outreach/templates")
        assert resp.status_code == 200
        templates = resp.json()
        assert len(templates) >= 3

        # 2. Test find contact
        resp = await ac.post("/api/outreach/find", json={"name": "Rohit Verma", "company": "Groww"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["domain"] == "groww.in"
        assert any(e["email"] == "rohit.verma@groww.in" for e in data["predicted_emails"])

        # 3. Test get settings
        resp = await ac.get("/api/outreach/settings")
        assert resp.status_code == 200

        # 4. Test history
        resp = await ac.get("/api/outreach/history")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

        # 5. Test company student positions
        resp = await ac.get("/api/outreach/company-positions?company=Meesho")
        assert resp.status_code == 200
        positions = resp.json()
        assert isinstance(positions, list)

        # 6. Test parse resume endpoint with sample text resume
        sample_resume = (
            "Apoorv Sharma\n"
            "apoorv.sharma@gmail.com | +91-9876543210 | Bangalore\n"
            "github.com/apoorv | linkedin.com/in/apoorv\n"
            "Education: B.Tech in Computer Science and Engineering, NIT Trichy (2027 Batch)\n"
            "Skills: Python, React, TypeScript, FastAPI, PostgreSQL, Docker, DSA\n"
            "Projects: Real-Time Job Scraping Engine for Indian Students\n"
        )
        files = {"resume_file": ("resume.txt", sample_resume.encode("utf-8"), "text/plain")}
        data = {
            "company": "Meesho",
            "target_position": "Backend Engineering Intern",
            "recruiter_name": "Priya Sharma",
        }
        resp = await ac.post("/api/outreach/parse-resume", files=files, data=data)
        assert resp.status_code == 200
        parsed = resp.json()
        assert parsed["profile"]["name"] == "Apoorv Sharma"
        assert parsed["profile"]["email"] == "apoorv.sharma@gmail.com"
        assert "Backend Engineering Intern" in parsed["suggested_subject"]
        assert "Meesho" in parsed["suggested_subject"]
        assert "Apoorv Sharma" in parsed["suggested_body"]
        assert "Python" in parsed["suggested_body"]

        # 7. Test craft-pitch-from-jd endpoint
        craft_payload = {
            "company": "Meesho",
            "target_position": "Backend Engineering Intern",
            "recruiter_name": "Priya Sharma",
            "job_description": "We are seeking a Backend Engineering Intern proficient in Python, FastAPI, and PostgreSQL to build high throughput services.",
            "candidate_profile": parsed["profile"],
        }
        craft_resp = await ac.post("/api/outreach/craft-pitch-from-jd", json=craft_payload)
        assert craft_resp.status_code == 200
        craft_data = craft_resp.json()
        assert "Backend Engineering Intern" in craft_data["suggested_subject"]
        assert "Priya" in craft_data["suggested_body"]
        assert any(sk in craft_data["matched_skills"] for sk in ["Python", "FastAPI", "PostgreSQL"])
