import io
import logging
import re
from typing import Any
from pydantic import BaseModel, Field
from pypdf import PdfReader

logger = logging.getLogger("jobh.resume_parser")

SKILLS_DICTIONARY = [
    # Languages
    "python", "java", "c++", "c", "c#", "golang", "go", "rust", "typescript", "javascript",
    "kotlin", "swift", "sql", "ruby", "php", "html", "css", "solidity",
    # Frameworks & Libraries
    "react", "react.js", "next.js", "nextjs", "node.js", "nodejs", "express", "fastapi",
    "django", "flask", "spring boot", "spring", "vue", "angular", "tailwind", "tailwindcss",
    "pytorch", "tensorflow", "keras", "scikit-learn", "pandas", "numpy", "opencv", "huggingface",
    "langchain", "llamaindex", "transformers", "llm", "rag",
    # Databases & Backend
    "postgresql", "postgres", "mysql", "mongodb", "redis", "kafka", "rabbitmq",
    "elasticsearch", "supabase", "firebase", "sqlite", "graphql", "rest api", "microservices",
    # DevOps & Tools
    "docker", "kubernetes", "aws", "gcp", "azure", "git", "github", "ci/cd", "linux", "bash",
    # Core CS
    "data structures", "algorithms", "dsa", "system design", "operating systems",
    "computer networks", "dbms", "oop",
]

COLLEGE_SIGNALS = [
    r"\b(iit|nit|iiit|bits\s*pilani|dtu|nsut|vit|manipal|thapar|jadavpur|coep|rvce|bmsce|msrit)\b",
    r"\b([a-z\s]+(?:institute|university|college|technology|engineering))\b",
]

BRANCH_SIGNALS = [
    r"\b(computer\s*science(?:\s*(?:and|&)\s*engineering)?|cse|cs)\b",
    r"\b(electronics(?:\s*(?:and|&)\s*communication)?|ece)\b",
    r"\b(artificial\s*intelligence(?:\s*(?:and|&)\s*machine\s*learning)?|ai[\s/-]*ml|data\s*science)\b",
    r"\b(information\s*technology|it)\b",
    r"\b(electrical\s*engineering|ee)\b",
]

BATCH_SIGNALS = [
    r"\b(202[5-8])\b",
    r"\b(?:class\s*of|batch\s*of|graduating\s*in)\s*(202[5-8])\b",
]


class ParsedCandidateProfile(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    college: str = ""
    branch: str = ""
    batch_year: str = ""
    key_skills: list[str] = Field(default_factory=list)
    github_url: str = ""
    linkedin_url: str = ""
    portfolio_url: str = ""
    top_projects: list[str] = Field(default_factory=list)
    raw_text: str = ""


class TailoredPitchResult(BaseModel):
    profile: ParsedCandidateProfile
    target_position: str
    company: str
    suggested_subject: str
    suggested_body: str
    matched_skills: list[str] = Field(default_factory=list)
    source: str = "smart_jd_matcher"


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extracts raw text from PDF bytes."""
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        text_parts: list[str] = []
        for page in reader.pages:
            t = page.extract_text()
            if t:
                text_parts.append(t)
        return "\n".join(text_parts).strip()
    except Exception as e:
        logger.warning("Error reading PDF: %s", e)
        # Fallback to ascii decode
        try:
            return file_bytes.decode("utf-8", errors="ignore")
        except Exception:
            return ""


def parse_resume_content(text: str) -> ParsedCandidateProfile:
    """Heuristically extracts key student profile fields from resume text."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    profile = ParsedCandidateProfile(raw_text=text[:3000])

    if not lines:
        return profile

    # 1. Candidate Name: usually the first non-empty line (clean of titles)
    for line in lines[:5]:
        clean_line = re.sub(r"[^a-zA-Z\s]", "", line).strip()
        words = clean_line.split()
        if 2 <= len(words) <= 4 and not any(kw in clean_line.lower() for kw in ["resume", "curriculum", "cv", "page", "email"]):
            profile.name = clean_line.title()
            break

    # 2. Email extraction
    email_match = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text)
    if email_match:
        profile.email = email_match.group(0)

    # 3. Phone number
    phone_match = re.search(r"(?:\+91[\-\s]?)?[6-9]\d{9}", text)
    if phone_match:
        profile.phone = phone_match.group(0)

    # 4. URLs: GitHub, LinkedIn, Portfolio
    gh_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+", text)
    if gh_match:
        profile.github_url = gh_match.group(0)
        if not profile.github_url.startswith("http"):
            profile.github_url = f"https://{profile.github_url}"

    li_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+", text)
    if li_match:
        profile.linkedin_url = li_match.group(0)
        if not profile.linkedin_url.startswith("http"):
            profile.linkedin_url = f"https://{profile.linkedin_url}"

    # 5. College / Institute
    for sig in COLLEGE_SIGNALS:
        col_match = re.search(sig, text, re.I)
        if col_match:
            cand = col_match.group(0).strip()
            if len(cand) >= 3 and len(cand) <= 45:
                profile.college = cand.title()
                break

    # 6. Branch / Major
    for sig in BRANCH_SIGNALS:
        b_match = re.search(sig, text, re.I)
        if b_match:
            profile.branch = b_match.group(0).strip().upper()
            break

    # 7. Batch Year
    for sig in BATCH_SIGNALS:
        yr_match = re.search(sig, text)
        if yr_match:
            profile.batch_year = yr_match.group(1) if len(yr_match.groups()) > 0 else yr_match.group(0)
            break

    # 8. Technical Skills
    text_lower = text.lower()
    found_skills: list[str] = []
    for skill in SKILLS_DICTIONARY:
        pattern = rf"\b{re.escape(skill)}\b" if len(skill) <= 4 else re.escape(skill)
        if re.search(pattern, text_lower):
            # Format nicely
            display_skill = skill.capitalize() if skill not in ["ai", "ml", "dsa", "sql", "api", "aws", "gcp", "ci/cd", "llm", "rag"] else skill.upper()
            if skill in ["react", "react.js"]:
                display_skill = "React"
            elif skill in ["node.js", "nodejs"]:
                display_skill = "Node.js"
            elif skill in ["next.js", "nextjs"]:
                display_skill = "Next.js"
            elif skill == "c++":
                display_skill = "C++"
            if display_skill not in found_skills:
                found_skills.append(display_skill)

    profile.key_skills = found_skills[:12]

    # 9. Top Projects extraction (heuristic: lines following 'Project' headers)
    proj_idx = -1
    for i, line in enumerate(lines):
        if re.search(r"^(projects|key projects|academic projects)", line, re.I):
            proj_idx = i
            break

    if proj_idx != -1:
        extracted_projs = []
        for line in lines[proj_idx + 1: proj_idx + 15]:
            if re.search(r"^(education|skills|experience|achievements|certifications)", line, re.I):
                break
            if len(line) > 15 and len(line) < 100 and not line.startswith("•"):
                extracted_projs.append(line.strip())
        profile.top_projects = extracted_projs[:3]

    return profile


def generate_tailored_pitch(
    profile: ParsedCandidateProfile,
    company: str,
    target_position: str,
    recruiter_name: str = "Hiring Team",
) -> TailoredPitchResult:
    """Generates an impactful, customized cold email pitch matching the student's resume to the target role."""
    cand_name = profile.name or "Candidate"
    college_str = profile.college or "Engineering College"
    branch_str = profile.branch or "Computer Science"
    batch_str = f"Class of {profile.batch_year}" if profile.batch_year else "Final/Pre-Final Year"
    comp_str = company.title() if company else "your company"
    pos_str = target_position.strip() or "Software Engineering Intern"
    r_first = recruiter_name.strip().split()[0] if recruiter_name.strip() else "Hiring Team"

    # Match skills to position
    top_skills_str = ", ".join(profile.key_skills[:6]) if profile.key_skills else "Python, React, TypeScript, DSA, System Design"

    # Format links
    links_part = []
    if profile.github_url:
        links_part.append(f"GitHub: {profile.github_url}")
    if profile.linkedin_url:
        links_part.append(f"LinkedIn: {profile.linkedin_url}")
    if profile.portfolio_url:
        links_part.append(f"Portfolio: {profile.portfolio_url}")
    links_line = " | ".join(links_part) if links_part else "GitHub: https://github.com | LinkedIn: https://linkedin.com"

    # Projects highlight
    if profile.top_projects:
        proj_line = f"• Featured Work: {'; '.join(profile.top_projects)}"
    else:
        proj_line = f"• Projects: Built scalable web applications and distributed backend architectures using {top_skills_str.split(',')[0]}"

    subject = f"Application: {pos_str} at {comp_str} - {cand_name} ({college_str})"

    body = f"""Hi {r_first},

Hope you are having a great week!

I saw that {comp_str} is actively expanding its tech team, and I am writing to express my strong interest in the {pos_str} role.

A quick summary of my profile:
• Education: B.Tech in {branch_str}, {college_str} ({batch_str})
• Core Technical Stack: {top_skills_str}
{proj_line}
• Profile Links: {links_line}

Given my hands-on background and enthusiasm for building robust products, I am confident I can make an immediate contribution to {comp_str}'s engineering initiatives for the {pos_str} opening.

I have attached my resume for your consideration. Would you be open to a brief conversation or forwarding my application to the engineering hiring team?

Thank you so much for your time!

Best regards,
{cand_name}
{profile.phone or '+91-XXXXXXXXXX'}
{profile.email or 'your-email@gmail.com'}"""

    return TailoredPitchResult(
        profile=profile,
        target_position=pos_str,
        company=comp_str,
        suggested_subject=subject,
        suggested_body=body,
        matched_skills=profile.key_skills[:5],
        source="template_tailor",
    )


async def craft_pitch_from_jd_and_resume(
    profile: ParsedCandidateProfile,
    company: str,
    target_position: str,
    job_description: str = "",
    recruiter_name: str = "Hiring Team",
    gemini_api_key: str = "",
) -> TailoredPitchResult:
    """Uses Google Gemini API or intelligent JD keyword matching to craft a personalized cold application email using the JD and resume."""
    cand_name = profile.name or "Candidate"
    college_str = profile.college or "Engineering College"
    branch_str = profile.branch or "Computer Science"
    batch_str = f"Class of {profile.batch_year}" if profile.batch_year else "Final/Pre-Final Year"
    comp_str = company.title() if company else "Company"
    pos_str = target_position.strip() or "Software Engineering Intern"
    r_first = recruiter_name.strip().split()[0] if recruiter_name.strip() and recruiter_name != "Hiring Team" else "Hiring Team"

    # 1. Extract and match technical keywords from JD against resume
    jd_lower = (job_description or "").lower()
    jd_skills: list[str] = []
    for skill in SKILLS_DICTIONARY:
        pattern = rf"\b{re.escape(skill)}\b" if len(skill) <= 4 else re.escape(skill)
        if re.search(pattern, jd_lower):
            jd_skills.append(skill)

    matched_skills = [
        s for s in profile.key_skills
        if s.lower() in jd_skills or any(js in s.lower() for js in jd_skills)
    ]
    if not matched_skills:
        matched_skills = profile.key_skills[:4]

    # 2. Try Google Gemini API if configured
    if gemini_api_key.strip():
        try:
            import httpx
            import json as pyjson

            prompt = f"""You are an elite career advisor crafting a direct, high-impact cold application email from a college student to a tech recruiter.

Candidate Resume Profile:
- Name: {cand_name}
- College: {college_str}
- Branch / Major: {branch_str}
- Batch: {batch_str}
- Skills: {', '.join(profile.key_skills)}
- Featured Projects: {'; '.join(profile.top_projects)}
- GitHub: {profile.github_url} | LinkedIn: {profile.linkedin_url}
- Phone: {profile.phone} | Email: {profile.email}

Target Role:
- Company: {comp_str}
- Position: {pos_str}
- Recruiter Name: {recruiter_name}
- Job Description (JD):
\"\"\"{job_description[:2500] if job_description else pos_str}\"\"\"

Instructions:
1. Return a JSON object with keys "subject" and "body".
2. The subject should be: Application: {pos_str} at {comp_str} - {cand_name} ({college_str})
3. The body should be polite, concise (150-200 words), and directly reference the candidate's technical skills that align with the requirements in the JD.
4. Keep it genuine, humble, and professional."""

            async with httpx.AsyncClient(timeout=6.0) as client:
                g_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_api_key.strip()}"
                payload = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"}
                }
                resp = await client.post(g_url, json=payload)
                if resp.status_code == 200:
                    res_json = resp.json()
                    raw_ai_text = res_json["candidates"][0]["content"]["parts"][0]["text"]
                    ai_data = pyjson.loads(raw_ai_text)
                    return TailoredPitchResult(
                        profile=profile,
                        target_position=pos_str,
                        company=comp_str,
                        suggested_subject=ai_data.get("subject", f"Application: {pos_str} at {comp_str} - {cand_name}"),
                        suggested_body=ai_data.get("body", ""),
                        matched_skills=matched_skills,
                        source="gemini_ai",
                    )
        except Exception as e:
            logger.debug("Gemini AI pitch generation skipped or failed: %s", e)

    # 3. Smart JD Matcher (Zero-Key Algorithmic Fallback)
    matched_skills_str = ", ".join(matched_skills) if matched_skills else "Python, React, TypeScript, DSA"
    other_skills = [s for s in profile.key_skills if s not in matched_skills][:3]
    other_skills_str = f" alongside {', '.join(other_skills)}" if other_skills else ""

    links_part = []
    if profile.github_url:
        links_part.append(f"GitHub: {profile.github_url}")
    if profile.linkedin_url:
        links_part.append(f"LinkedIn: {profile.linkedin_url}")
    if profile.portfolio_url:
        links_part.append(f"Portfolio: {profile.portfolio_url}")
    links_line = " | ".join(links_part) if links_part else "GitHub: https://github.com | LinkedIn: https://linkedin.com"

    proj_line = f"• Projects: {'; '.join(profile.top_projects)}" if profile.top_projects else f"• Relevant Projects: Built production web services and scalable microservices using {matched_skills[0] if matched_skills else 'modern stacks'}"

    subject = f"Application: {pos_str} at {comp_str} - {cand_name} ({college_str})"

    body = f"""Hi {r_first},

I hope this email finds you well.

I saw the opening for the {pos_str} role at {comp_str} and wanted to reach out directly. After reviewing the job requirements—specifically the emphasis on {matched_skills_str}—I believe my technical experience and project work make me a strong candidate for this position.

A brief snapshot of my qualifications:
• Education: B.Tech in {branch_str}, {college_str} ({batch_str})
• Matched Stack for this Role: {matched_skills_str}{other_skills_str}
{proj_line}
• Profile Links: {links_line}

Given my hands-on background building robust systems and quick learning curve, I am eager to contribute to {comp_str}'s engineering goals for the {pos_str} team.

I have attached my resume for your review. Would you be open to a brief conversation or forwarding my application to the engineering hiring team?

Thank you so much for your time and consideration!

Best regards,
{cand_name}
{profile.phone or '+91-XXXXXXXXXX'}
{profile.email or 'your-email@gmail.com'}"""

    return TailoredPitchResult(
        profile=profile,
        target_position=pos_str,
        company=comp_str,
        suggested_subject=subject,
        suggested_body=body,
        matched_skills=matched_skills,
        source="smart_jd_matcher",
    )
