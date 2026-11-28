from app.services.classifier import classify_job


def test_accepts_software_intern_india():
    res = classify_job(
        title="Software Engineering Intern (Summer 2027)",
        description_text="Looking for 3rd year B.Tech students skilled in React, Python, and SQL. Stipend: ₹40,000/month.",
        location="Bengaluru, India",
        is_remote=False,
    )
    assert res is not None
    assert res.level == "intern"
    assert res.region == "india"
    assert "swe-core" in res.tracks or "fullstack" in res.tracks or "backend" in res.tracks
    assert "2027 Batch" in res.eligibility_tags
    assert "India" in res.eligibility_tags
    assert res.stipend_or_salary == "₹40,000/month"


def test_accepts_ai_ml_intern_remote():
    res = classify_job(
        title="AI/ML Research Intern",
        description_text="Working on LLMs, PyTorch, RAG architectures for autonomous agents. Stipend: $50/hr.",
        location="Remote (Global)",
        is_remote=True,
    )
    assert res is not None
    assert res.level == "intern"
    assert res.region == "remote_global"
    assert "ai-ml" in res.tracks
    assert res.stipend_or_salary == "$50/hr"


def test_rejects_abroad_onsite_roles():
    # Foreign on-site roles are impossible for Indian college students
    res = classify_job(
        title="Software Engineering Intern",
        description_text="Python and C++ systems.",
        location="San Francisco, CA",
        is_remote=False,
    )
    assert res is None

    # US-only remote is also rejected
    res_us_only = classify_job(
        title="Backend Intern",
        description_text="Must reside in US.",
        location="Remote (US)",
        is_remote=True,
    )
    assert res_us_only is None


def test_accepts_ece_embedded_intern_pune():
    res = classify_job(
        title="Embedded Systems & Firmware Intern",
        description_text="Designing STM32 microcontroller firmware, RTOS, C++, and PCB hardware debugging for IoT.",
        location="Pune, India",
        is_remote=False,
    )
    assert res is not None
    assert res.level == "intern"
    assert res.region == "india"
    assert "ece-embedded" in res.tracks


def test_accepts_fresher_new_grad_india():
    res = classify_job(
        title="Associate Software Engineer (2026 Batch)",
        description_text="Campus hiring for fresh graduates (0-1 years exp). Full stack development with Node.js and TypeScript. Salary: 12 LPA.",
        location="Hyderabad, India",
        is_remote=False,
    )
    assert res is not None
    assert res.level == "fresher"
    assert res.region == "india"
    assert "fullstack" in res.tracks
    assert res.stipend_or_salary == "12 LPA"


def test_rejects_senior_roles():
    assert classify_job("Senior Backend Engineer", "Python, Go, 5 years exp.", location="Bengaluru", is_remote=False) is None
    assert classify_job("Staff ML Engineer", "Distributed training", location="India", is_remote=True) is None
    assert classify_job("Principal Software Architect", "System design", location="Bengaluru", is_remote=False) is None
    assert classify_job("Tech Lead - Full Stack", "Leading a team of 6 engineers", location="India", is_remote=True) is None
    assert classify_job("SDE-2 (3+ years experience)", "Backend scaling", location="Bengaluru", is_remote=False) is None


def test_rejects_non_tech_roles():
    assert classify_job("Account Executive - Enterprise Sales", "B2B SaaS", location="Bengaluru", is_remote=False) is None
    assert classify_job("Talent Acquisition Recruiter", "HR hiring", location="Bengaluru", is_remote=False) is None
    assert classify_job("Marketing Content Intern", "Writing blogs and SEO", location="Bengaluru", is_remote=False) is None
    assert classify_job("Finance Associate", "Accounts and billing", location="Bengaluru", is_remote=False) is None
    assert classify_job("Technical Consultant, Enterprise", "Consulting", location="Bengaluru", is_remote=False) is None


def test_rejects_high_experience_in_body():
    res = classify_job(
        title="Software Engineer",
        description_text="Must have at least 4 years of experience in distributed systems and Kubernetes.",
        location="Bengaluru, India",
        is_remote=False,
    )
    assert res is None


def test_rejects_phd_only_without_undergrad():
    res = classify_job(
        title="Machine Learning Scientist",
        description_text="Ph.D. required in Computer Science or Statistics.",
        location="Bengaluru, India",
        is_remote=False,
    )
    assert res is None
