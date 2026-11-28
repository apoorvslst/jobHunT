import re
from typing import Literal
from app.models import ClassificationResult

# Senior roles to strictly reject
SENIOR_TITLE_RE = re.compile(
    r"\b(senior|sr\.?|staff|principal|distinguished|lead|tech\s*lead|team\s*lead|"
    r"manager|director|vp|vice\s*president|head\s*of|architect|fellow|"
    r"sde[\s-]*(?:ii|iii|iv|2|3|4)|level\s*[3-9]|l[4-9]|(?:ii|iii|iv))\b",
    re.I,
)

INTERN_TITLE_EXCEPTION_RE = re.compile(
    r"\b(intern|internship|co-?op)\b",
    re.I,
)

# Non-tech titles to strictly reject
NON_TECH_RE = re.compile(
    r"\b(account\s*executive|sales\s*rep|sdr|bdr|recruiter|sourcer|talent\s*acquisition|"
    r"human\s*resources|hr\s*intern|people\s*(?:operations|ops)|marketing|social\s*media|copywriter|"
    r"learning\s*experience|instructional\s*design|curriculum|"
    r"legal\s*counsel|accountant|accounts\s*payable|accounts\s*receivable|finance|payroll|supply\s*chain|customer\s*support|"
    r"consultant|partner\s*development|business\s*development|operations\s*manager|"
    r"administrative|growth\s*gtm|strategist|event\s*manager|buyer|billing)\b",
    re.I,
)

# Must have an engineering/tech signal in title
TECH_TITLE_SIGNAL = re.compile(
    r"\b(software|developer|engineer|sde|swe|ai\b|ml\b|frontend|front-end|backend|back-end|"
    r"fullstack|full-stack|embedded|firmware|vlsi|fpga|hardware|robotics|data\s*(?:analyst|scientist|engineer)|"
    r"devops|cloud|platform|security|qa|test|automation|coder|programmer|tech|research\s*intern|intern|fellowship)\b",
    re.I,
)

# Intern signals
INTERN_RE = re.compile(
    r"\b(intern|internship|co-?op|summer\s*202[6-8]|winter\s*202[6-8]|spring\s*202[7-8]|"
    r"industrial\s*training|student\s*researcher|apprentice|fellowship|3rd\s*year|4th\s*year|pre-?final\s*year)\b",
    re.I,
)

# Fresher / entry-level signals in title
FRESHER_TITLE_RE = re.compile(
    r"\b(new\s*grad|graduate|fresher|entry[\s-]?level|junior|jr\.?|trainee|get\b|graduate\s*engineer|"
    r"sde[\s-]*(?:1|i)\b|software\s*engineer[\s-]*(?:1|i)\b|associate\s+(?:software|engineer)|campus\s*(?:hire|recruit))\b",
    re.I,
)

# Fresher signals in description (Note: strictly avoids bare 'be' bug)
FRESHER_BODY_RE = re.compile(
    r"\b(0[\s-]*[to-]*\s*[12]\s*years?(?:\s+of)?(?:\s+exp)?|fresh\s*graduate|class\s*of\s*202[5-8]|"
    r"202[5-8]\s*batch|final\s*year\s*student|b\.?tech\b|b\.e\.\s+(?:degree|in)|bachelor(?:'s)?\s+(?:degree|of\s+engineering))\b",
    re.I,
)

# Years of experience check
YEARS_EXP_RE = re.compile(
    r"(\d+)\s*\+?\s*(?:to\s*\d+\s*)?years?\s+(?:of\s+)?(?:experience|exp|relevant|industry)",
    re.I,
)

PHD_ONLY_RE = re.compile(r"ph\.?d\.?\s+(?:is\s+)?required", re.I)
UNDERGRAD_RE = re.compile(r"\b(b\.?tech|b\.e\.|bachelor|bs|undergrad)\b", re.I)

# Geographic filters
INDIA_LOC_RE = re.compile(
    r"\b(india|bengaluru|bangalore|hyderabad|pune|mumbai|gurgaon|gurugram|noida|"
    r"delhi|ncr|chennai|ahmedabad|kolkata|remote\s*-\s*india|india\s*-\s*remote)\b",
    re.I,
)

REMOTE_LOC_RE = re.compile(
    r"\b(remote|anywhere|worldwide|global|work\s*from\s*home|wfh|telecommute)\b",
    re.I,
)

US_ONLY_RE = re.compile(
    r"\b(remote\s*[-–(]?\s*(?:us|usa|united\s*states|north\s*america|emea|europe|uk|canada|latam|apac)\b|"
    r"us\s*only|usa\s*only|united\s*states\s*only|must\s*reside\s*in\s*(?:the\s*)?us|"
    r"canada\s*only|uk\s*only|europe\s*only|europe\s*timezone|"
    r"(?:,\s*|\b)(?:usa|united\s*states)\b|"
    r"\b(?:al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|in|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|ok|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy)\s*[-–]\s*remote\b|"
    r"remote\s*[-–]\s*.*\b(?:al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|ok|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy)\b)\b",
    re.I,
)

# Compensation regex tailored for INR & clear USD rates
INR_COMP_RE = re.compile(
    r"(?:(?:₹|INR|Rs\.?)\s*\d[\d,.]*\s*(?:k|lpa|per\s*month|/month|/mo|lakhs?|lac)?|\b\d+(?:\.\d+)?\s*[-–to]+\s*\d+(?:\.\d+)?\s*LPA|\b\d+(?:\.\d+)?\s*LPA|\b\d+k\s*/\s*(?:month|mo)\b)",
    re.I,
)
USD_COMP_RE = re.compile(
    r"\$\s*\d[\d,.]*\s*(?:/hr|/hour|/mo|/month|/yr|/year|k/yr|k\s*/\s*year)",
    re.I,
)

TRACK_KEYWORDS: dict[str, list[str]] = {
    "ai-ml": [
        "ai", "ml", "machine learning", "deep learning", "llm", "genai", "rag",
        "nlp", "computer vision", "pytorch", "tensorflow", "data scientist", "mlops", "transformers"
    ],
    "fullstack": [
        "full stack", "full-stack", "fullstack", "mern", "next.js", "nextjs",
        "react", "node.js", "nodejs", "typescript", "django", "fastapi"
    ],
    "backend": [
        "backend", "back-end", "api", "microservices", "distributed systems",
        "golang", "rust", "java", "spring boot", "postgresql", "kafka", "redis"
    ],
    "frontend": [
        "frontend", "front-end", "ui engineer", "react", "vue", "svelte", "css", "tailwind"
    ],
    "ece-embedded": [
        "embedded", "firmware", "rtos", "vlsi", "fpga", "verilog",
        "systemverilog", "asic", "pcb", "robotics", "ros", "ros2", "microcontroller",
        "stm32", "arm cortex", "iot", "kernel driver", "device driver"
    ],
    "data": [
        "data engineer", "data analytics", "data analyst", "spark", "airflow", "snowflake", "sql", "etl", "big data"
    ],
    "devops-cloud": [
        "devops", "sre", "kubernetes", "docker", "terraform", "aws", "gcp", "ci/cd", "cloud"
    ],
    "mobile": [
        "android", "ios", "swift", "kotlin", "flutter", "react native"
    ],
    "swe-core": [
        "software engineer", "software developer", "sde", "swe", "c++", "python developer"
    ],
}


def classify_job(
    title: str,
    description_text: str,
    location: str = "Unspecified",
    is_remote: bool = False,
) -> ClassificationResult | None:
    norm_title = title.strip()
    norm_desc = description_text.strip()
    norm_loc = location.strip()
    full_text = f"{norm_title}\n{norm_desc}"

    # 1. Hard Reject: Senior titles (unless explicitly intern)
    is_intern_title = bool(INTERN_TITLE_EXCEPTION_RE.search(norm_title))
    if SENIOR_TITLE_RE.search(norm_title) and not is_intern_title:
        return None

    # 2. Hard Reject: Non-tech roles
    if NON_TECH_RE.search(norm_title):
        return None

    # 3. Must have a tech/software/hardware signal in title or first line
    if not TECH_TITLE_SIGNAL.search(norm_title):
        return None

    # 4. Hard Reject: On-site Abroad (US / UK / Europe without Remote)
    is_india = bool(INDIA_LOC_RE.search(norm_loc) or INDIA_LOC_RE.search(full_text[:500]))
    is_remote_flag = is_remote or bool(REMOTE_LOC_RE.search(norm_loc) or REMOTE_LOC_RE.search(norm_title))
    has_us_only_restriction = bool(US_ONLY_RE.search(norm_loc) or US_ONLY_RE.search(full_text[:600]))

    if has_us_only_restriction:
        return None

    # If it is outside India, it MUST be 100% remote! Foreign on-site roles are useless for Indian college students.
    if not is_india and not is_remote_flag:
        return None

    region: Literal["india", "remote_global"] = "india" if is_india else "remote_global"

    # 5. Hard Reject: Excessive experience in description (when not intern title)
    if not is_intern_title and not FRESHER_TITLE_RE.search(norm_title):
        exp_matches = YEARS_EXP_RE.findall(norm_desc)
        for min_exp_str in exp_matches:
            try:
                min_exp = int(min_exp_str)
                if min_exp >= 2:
                    return None
            except ValueError:
                pass

    # 6. Hard Reject: PhD only without undergrad
    if PHD_ONLY_RE.search(norm_desc) and not UNDERGRAD_RE.search(full_text):
        return None

    # 7. Level Determination (Intern vs Fresher)
    level: Literal["intern", "fresher"] | None = None
    if INTERN_RE.search(norm_title) or INTERN_RE.search(norm_desc[:1200]):
        level = "intern"
    elif FRESHER_TITLE_RE.search(norm_title) or FRESHER_BODY_RE.search(norm_desc[:1500]):
        level = "fresher"

    if not level:
        return None

    # 8. Track Identification
    search_scope = (norm_title + " " + norm_desc[:2500]).lower()
    matched_tracks: list[str] = []

    for track, keywords in TRACK_KEYWORDS.items():
        for kw in keywords:
            pattern = rf"\b{re.escape(kw)}\b" if len(kw) <= 5 else re.escape(kw)
            if re.search(pattern, search_scope):
                matched_tracks.append(track)
                break

    if not matched_tracks:
        if re.search(r"\b(developer|engineer|programmer|coder|sde|swe)\b", norm_title, re.I):
            matched_tracks.append("swe-core")
        else:
            return None

    # 9. Eligibility Tags
    eligibility_tags: list[str] = []
    if level == "intern":
        eligibility_tags.append("Intern")
    else:
        eligibility_tags.append("Fresher / 0-1 YOE")

    if is_india:
        eligibility_tags.append("India")
    else:
        eligibility_tags.append("Global Remote")

    if is_remote_flag:
        eligibility_tags.append("Remote")

    if re.search(r"\b2027\b", full_text):
        eligibility_tags.append("2027 Batch")
    if re.search(r"\b2026\b", full_text):
        eligibility_tags.append("2026 Batch")
    if re.search(r"\b2028\b", full_text):
        eligibility_tags.append("2028 Batch")
    if re.search(r"\b(3rd|third|4th|fourth|final|pre-final)\s*year\b", full_text, re.I):
        eligibility_tags.append("3rd/4th Year")
    if re.search(r"\b(b\.?tech|b\.e\.)\b", full_text, re.I):
        eligibility_tags.append("B.Tech / B.E.")

    # 10. Extract Stipend or Salary (Clean & Accurate)
    stipend_or_salary: str | None = None
    # Check INR first
    inr_match = INR_COMP_RE.search(full_text)
    if inr_match:
        val = inr_match.group(0).strip()
        if len(val) >= 3 and len(val) <= 30:
            stipend_or_salary = val
    elif region == "remote_global":
        usd_match = USD_COMP_RE.search(full_text)
        if usd_match:
            val = usd_match.group(0).strip()
            if len(val) >= 4 and len(val) <= 25:
                stipend_or_salary = val

    # 11. Relevance Score Calculation (Prioritize India student roles)
    relevance_score = 50
    if is_india:
        relevance_score += 25  # Heavy focus on Indian jobs
    if level == "intern":
        relevance_score += 15
    else:
        relevance_score += 10

    high_demand_tracks = {"ai-ml", "fullstack", "ece-embedded"}
    if any(t in high_demand_tracks for t in matched_tracks):
        relevance_score += 10

    relevance_score = min(100, relevance_score)

    return ClassificationResult(
        level=level,
        region=region,
        tracks=matched_tracks,
        eligibility_tags=eligibility_tags,
        relevance_score=relevance_score,
        stipend_or_salary=stipend_or_salary,
    )
