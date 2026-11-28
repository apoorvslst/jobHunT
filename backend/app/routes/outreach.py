import json
import logging
from typing import Any
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.services.contact_finder import (
    CompanyRecruitersResult,
    RecruiterContactResult,
    fetch_company_recruiters,
    find_recruiter_contacts,
    get_company_student_positions,
    save_verified_recruiter_contact,
)
from app.services.resume_parser import (
    ParsedCandidateProfile,
    TailoredPitchResult,
    craft_pitch_from_jd_and_resume,
    extract_text_from_pdf,
    generate_tailored_pitch,
    parse_resume_content,
)
from app.services.mailer import (
    DEFAULT_TEMPLATES,
    EmailSettings,
    OutreachLogItem,
    SendEmailResult,
    _send_smtp_sync,
    get_outreach_history,
    get_saved_email_settings,
    save_email_settings,
    send_cold_email,
)

logger = logging.getLogger("jobh.routes.outreach")
router = APIRouter(prefix="/api/outreach", tags=["outreach"])


class FindRecruiterRequest(BaseModel):
    company: str
    name: str = ""


class SaveRecruiterContactRequest(BaseModel):
    recruiter_name: str
    company_name: str
    email: str
    role_title: str = "Talent Acquisition / Recruiter"
    phone: str = ""
    linkedin_url: str = ""
    source: str = "Google / LinkedIn Search"
    notes: str = ""


class TestSmtpRequest(BaseModel):
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str
    smtp_password: str
    use_tls: bool = True


@router.post("/find", response_model=RecruiterContactResult)
async def find_recruiter(req: FindRecruiterRequest):
    """Finds recruiter email patterns, verifies domain MX, and retrieves known contacts for a specific recruiter or company."""
    if not req.company.strip():
        raise HTTPException(status_code=400, detail="Company name or domain is required")

    return await find_recruiter_contacts(req.name.strip(), req.company.strip())


@router.get("/company-recruiters", response_model=CompanyRecruitersResult)
async def get_company_recruiters_endpoint(company: str):
    """Dynamically fetches all recruiters and talent acquisition leads for a company."""
    if not company.strip():
        raise HTTPException(status_code=400, detail="Company query is required")
    return await fetch_company_recruiters(company.strip())


@router.post("/save-contact")
async def save_contact_endpoint(req: SaveRecruiterContactRequest):
    """Saves a verified recruiter contact discovered on Google or LinkedIn."""
    if not req.email.strip() or "@" not in req.email:
        raise HTTPException(status_code=400, detail="Valid email address is required")
    if not req.recruiter_name.strip():
        raise HTTPException(status_code=400, detail="Recruiter name is required")
    if not req.company_name.strip():
        raise HTTPException(status_code=400, detail="Company name is required")

    return await save_verified_recruiter_contact(
        recruiter_name=req.recruiter_name,
        company_name=req.company_name,
        email=req.email,
        role_title=req.role_title,
        phone=req.phone,
        linkedin_url=req.linkedin_url,
        source=req.source,
        notes=req.notes,
    )


@router.get("/company-positions")
async def get_positions_for_company(company: str):
    """Returns all positions open at this company specifically suitable for 3rd/4th year college students and freshers."""
    if not company.strip():
        raise HTTPException(status_code=400, detail="Company query is required")
    return await get_company_student_positions(company.strip())


@router.post("/parse-resume", response_model=TailoredPitchResult)
async def parse_resume_and_tailor_pitch(
    resume_file: UploadFile = File(...),
    company: str = Form(""),
    target_position: str = Form(""),
    recruiter_name: str = Form("Hiring Team"),
):
    """Parses candidate resume, extracts skills, college, batch, and auto-generates a tailored cold pitch."""
    file_bytes = await resume_file.read()
    filename = (resume_file.filename or "").lower()

    if filename.endswith(".pdf"):
        text = extract_text_from_pdf(file_bytes)
    else:
        try:
            text = file_bytes.decode("utf-8", errors="ignore")
        except Exception:
            text = ""

    if not text.strip():
        raise HTTPException(status_code=400, detail="Unable to extract text from the uploaded resume file. Please ensure it is a valid PDF or text document.")

    profile = parse_resume_content(text)
    pitch_result = generate_tailored_pitch(
        profile=profile,
        company=company,
        target_position=target_position,
        recruiter_name=recruiter_name,
    )
    return pitch_result


class CraftPitchFromJdRequest(BaseModel):
    company: str
    target_position: str
    recruiter_name: str = "Hiring Team"
    job_id: int | None = None
    job_description: str = ""
    candidate_profile: ParsedCandidateProfile | None = None


@router.post("/craft-pitch-from-jd", response_model=TailoredPitchResult)
async def craft_pitch_from_jd_endpoint(req: CraftPitchFromJdRequest):
    """Crafts cold application pitch tailored specifically to a job description (JD) and student resume."""
    from app.database import get_db
    from app.services.mailer import get_saved_email_settings

    jd_text = req.job_description

    # If job_id was passed and no JD text given, fetch from jobs table
    if req.job_id and not jd_text.strip():
        async with get_db() as db:
            async with db.execute(
                "SELECT description_text, description_html FROM jobs WHERE id = ?",
                (req.job_id,),
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    jd_text = row["description_text"] or row["description_html"] or ""

    # If candidate profile is empty, use defaults
    profile = req.candidate_profile or ParsedCandidateProfile()

    # Load saved settings for Gemini key
    settings = await get_saved_email_settings()

    return await craft_pitch_from_jd_and_resume(
        profile=profile,
        company=req.company,
        target_position=req.target_position,
        job_description=jd_text,
        recruiter_name=req.recruiter_name,
        gemini_api_key=settings.gemini_api_key,
    )


@router.post("/send", response_model=SendEmailResult)
async def send_email_endpoint(
    to_email: str = Form(...),
    to_name: str = Form(""),
    company: str = Form(""),
    subject: str = Form(...),
    body_text: str = Form(...),
    resume_file: UploadFile | None = File(None),
    custom_smtp_json: str | None = Form(None),
):
    """Directly sends cold email pitch with resume attachment to the recruiter."""
    attachment_bytes: bytes | None = None
    attachment_name: str | None = None

    if resume_file:
        attachment_bytes = await resume_file.read()
        attachment_name = resume_file.filename or "Resume.pdf"

    custom_smtp: EmailSettings | None = None
    if custom_smtp_json:
        try:
            d = json.loads(custom_smtp_json)
            custom_smtp = EmailSettings(**d)
        except Exception as e:
            logger.warning("Failed parsing custom_smtp_json: %s", e)

    res = await send_cold_email(
        to_email=to_email.strip(),
        to_name=to_name.strip(),
        company=company.strip(),
        subject=subject.strip(),
        body_text=body_text.strip(),
        attachment_bytes=attachment_bytes,
        attachment_name=attachment_name,
        custom_smtp=custom_smtp,
    )

    if not res.success:
        raise HTTPException(status_code=400, detail=res.error or "Failed to deliver email")

    return res


@router.get("/templates")
async def get_templates():
    """Returns cold outreach templates tailored for Indian college students & freshers."""
    return DEFAULT_TEMPLATES


@router.get("/settings")
async def get_settings():
    """Returns saved email configuration with masked password."""
    saved = await get_saved_email_settings()
    masked = saved.model_dump()
    if masked["smtp_password"]:
        masked["smtp_password"] = "••••••••"
        masked["has_password"] = True
    else:
        masked["has_password"] = False
    return masked


@router.post("/settings")
async def update_settings(settings: EmailSettings):
    """Updates user SMTP configuration."""
    if settings.smtp_password == "••••••••":
        # Keep existing password if not modified
        current = await get_saved_email_settings()
        settings.smtp_password = current.smtp_password

    await save_email_settings(settings)
    return {"status": "ok", "message": "Email settings saved successfully"}


@router.post("/test-smtp")
async def test_smtp(req: TestSmtpRequest):
    """Verifies that the provided SMTP credentials authenticate properly."""
    try:
        import asyncio
        import smtplib

        def _test():
            if req.smtp_port == 465:
                server = smtplib.SMTP_SSL(req.smtp_host, req.smtp_port, timeout=8)
            else:
                server = smtplib.SMTP(req.smtp_host, req.smtp_port, timeout=8)
                if req.use_tls:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
            server.login(req.smtp_user, req.smtp_password)
            server.quit()
            return True

        await asyncio.to_thread(_test)
        return {"status": "ok", "message": "SMTP connection & authentication successful!"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"SMTP authentication failed: {e}")


@router.get("/history", response_model=list[OutreachLogItem])
async def list_history():
    """Retrieves outreach email log history."""
    return await get_outreach_history(limit=50)
