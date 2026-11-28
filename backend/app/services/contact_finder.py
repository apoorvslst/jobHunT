import asyncio
import json
import logging
import re
import socket
from typing import Any
from pydantic import BaseModel, Field

from app.database import get_db

logger = logging.getLogger("jobh.contact_finder")

KNOWN_DOMAINS: dict[str, str] = {
    # Top Indian Startups, Unicorns & Tech Firms
    "meesho": "meesho.com",
    "cred": "cred.club",
    "groww": "groww.in",
    "zeta": "zeta.tech",
    "inmobi": "inmobi.com",
    "hackerrank": "hackerrank.com",
    "slice": "sliceit.com",
    "druva": "druva.com",
    "fampay": "fampay.in",
    "paytm": "paytm.com",
    "swiggy": "swiggy.in",
    "zomato": "zomato.com",
    "razorpay": "razorpay.com",
    "phonepe": "phonepe.com",
    "flipkart": "flipkart.com",
    "myntra": "myntra.com",
    "atlan": "atlan.com",
    "postman": "postman.com",
    "browserstack": "browserstack.com",
    "zerodha": "zerodha.com",
    "urbancompany": "urbancompany.com",
    "zepto": "zeptonow.com",
    "blinkit": "blinkit.com",
    "6sense": "6sense.com",
    "commerceiq": "commerceiq.ai",
    "miq": "miqdigital.com",
    "miqdigital": "miqdigital.com",
    "legion": "legion.co",
    "samsara": "samsara.com",
    "cleartax": "cleartax.in",
    "darwinbox": "darwinbox.com",
    "leadsquared": "leadsquared.com",
    "yellowai": "yellow.ai",
    "whatfix": "whatfix.com",
    "kreditbee": "kreditbee.in",
    "rapido": "rapido.bike",
    "ather": "atherenergy.com",
    "tekion": "tekion.com",
    "lenskart": "lenskart.com",
    "nykaa": "nykaa.com",
    "ola": "olacabs.com",
    "olaelectric": "olaelectric.com",
    "dunzo": "dunzo.com",
    "curefit": "cult.fit",
    "cultfit": "cult.fit",
    "unacademy": "unacademy.com",
    "dream11": "dream11.com",
    "upstox": "upstox.com",
    "jupiter": "jupiter.money",
    "fi": "fi.money",
    "sharechat": "sharechat.co",
    "bharatpe": "bharatpe.com",
    "coindcx": "coindcx.com",
    "navi": "navi.com",
    "delhivery": "delhivery.com",
    "porter": "porter.in",
    "jio": "jio.com",
    "airtel": "airtel.com",

    # IT Giants & India GCCs
    "tcs": "tcs.com",
    "infosys": "infosys.com",
    "wipro": "wipro.com",
    "hcl": "hcltech.com",
    "hcltech": "hcltech.com",
    "cognizant": "cognizant.com",
    "accenture": "accenture.com",
    "capgemini": "capgemini.com",
    "ltts": "ltts.com",
    "ltimindtree": "ltimindtree.com",

    # Top Global Tech, AI, Cloud & HFT
    "google": "google.com",
    "microsoft": "microsoft.com",
    "amazon": "amazon.com",
    "meta": "meta.com",
    "apple": "apple.com",
    "netflix": "netflix.com",
    "uber": "uber.com",
    "stripe": "stripe.com",
    "adobe": "adobe.com",
    "atlassian": "atlassian.com",
    "salesforce": "salesforce.com",
    "oracle": "oracle.com",
    "cisco": "cisco.com",
    "intel": "intel.com",
    "qualcomm": "qualcomm.com",
    "amd": "amd.com",
    "nvidia": "nvidia.com",
    "samsung": "samsung.com",
    "ti": "ti.com",
    "walmart": "walmart.com",
    "target": "target.com",
    "morganstanley": "morganstanley.com",
    "goldmansachs": "goldmansachs.com",
    "jpmorgan": "jpmorgan.com",
    "deshaw": "deshaw.com",
    "towerresearch": "tower-research.com",
    "graviton": "gravitonresearch.com",
    "media.net": "media.net",
    "medianet": "media.net",
    "intuit": "intuit.com",
    "paypal": "paypal.com",
    "servicenow": "servicenow.com",
    "sprinklr": "sprinklr.com",
    "cohesity": "cohesity.com",
    "rubrik": "rubrik.com",
    "nutanix": "nutanix.com",
    "linear": "linear.app",
    "notion": "makenotion.com",
    "figma": "figma.com",
    "perplexity": "perplexity.ai",
    "openai": "openai.com",
    "anthropic": "anthropic.com",
}


class CandidateEmail(BaseModel):
    email: str
    pattern: str
    confidence: int  # 0 to 100
    is_mx_valid: bool = False
    source: str = "pattern_prediction"
    is_pattern_verified: bool = False


class RecruiterContactResult(BaseModel):
    name: str
    company: str
    domain: str
    is_mx_valid: bool
    predicted_emails: list[CandidateEmail] = Field(default_factory=list)
    verified_contacts: list[dict[str, Any]] = Field(default_factory=list)
    phone_numbers: list[str] = Field(default_factory=list)
    company_open_roles: list[dict[str, Any]] = Field(default_factory=list)


def clean_name(name: str) -> tuple[str, str]:
    """Splits full name into clean first name and last name, handling titles, LinkedIn tags, and separators."""
    if not name:
        return "", ""

    # 1. Remove bracketed or parenthesized annotations (e.g. "(She/Her)", "[Hiring]", "(Talent Acquisition)")
    clean = re.sub(r"\([^)]*\)", "", name)
    clean = re.sub(r"\[[^\]]*\]", "", clean)

    # 2. Split on common professional title/company separators and keep only the name part
    for sep in ["|", "–", "—", "-", ",", "•", ":", "/", " at ", " @ "]:
        if sep in clean:
            clean = clean.split(sep)[0]

    # 3. Clean characters
    clean = re.sub(r"[^a-zA-Z\s]", " ", clean).strip().lower()
    words = [w for w in clean.split() if w]

    # 4. Filter out honorifics / professional titles
    noise_words = {
        "dr", "mr", "mrs", "ms", "prof", "phr", "sphr", "shrm", "shrmcp", "shrmscp",
        "mba", "hr", "recruiter", "talent", "acquisition", "lead", "head", "hiring", "sourcer"
    }
    filtered_words = [w for w in words if w not in noise_words]

    if not filtered_words:
        filtered_words = words

    if not filtered_words:
        return "", ""
    if len(filtered_words) == 1:
        return filtered_words[0], ""

    # Standard convention: first token is first name, last token is surname/last name
    first = filtered_words[0]
    last = filtered_words[-1]
    return first, last


BANNED_ATS_DOMAINS: set[str] = {
    "lever.co",
    "greenhouse.io",
    "ashbyhq.com",
    "myworkdayjobs.com",
    "workday.com",
    "icims.com",
    "smartrecruiters.com",
    "workable.com",
    "jobvite.com",
    "bamboohr.com",
    "recruitee.com",
    "ycombinator.com",
    "taleo.net",
    "successfactors.com",
    "brassring.com",
    "rippling-ats.com",
    "personio.de",
    "pinpointhq.com",
    "breezy.hr",
    "freshteam.com",
    "github.com",
    "notion.site",
    "linkedin.com",
    "indeed.com",
    "naukri.com",
    "glassdoor.com",
    "foundit.in",
    "instahyre.com",
    "wellfound.com",
    "angel.co",
    "hirist.tech",
    "unstop.com",
}


def is_banned_ats_domain(domain: str) -> bool:
    """Checks if a domain is an ATS platform or job board rather than a company's corporate email domain."""
    if not domain:
        return True
    dom = domain.strip().lower()
    if dom.startswith("www."):
        dom = dom[4:]
    if dom in BANNED_ATS_DOMAINS:
        return True
    return any(dom == b or dom.endswith(f".{b}") for b in BANNED_ATS_DOMAINS)


async def fetch_live_company_domain(company_str: str) -> str | None:
    """Queries live company autocomplete API to resolve real website domains for unknown companies."""
    try:
        import httpx
        clean_q = re.sub(r"[^a-zA-Z0-9\s]", "", company_str).strip()
        if not clean_q or len(clean_q) < 3:
            return None
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(
                f"https://autocomplete.clearbit.com/v1/companies/suggest?query={clean_q}",
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            if resp.status_code == 200:
                results = resp.json()
                for item in results:
                    dom = item.get("domain", "").lower().strip()
                    if dom and not is_banned_ats_domain(dom):
                        return dom
    except Exception as e:
        logger.debug("Live company domain query skipped: %s", e)
    return None


async def resolve_company_domain(company_str: str) -> str:
    """Resolves company name into its primary corporate email domain with fuzzy matching and ATS rejection."""
    import difflib
    comp = company_str.strip().lower()

    # 1. Direct domain entered (e.g. 'meesho.com' or 'https://meesho.com')
    if "." in comp and not comp.endswith("."):
        direct = comp.replace("https://", "").replace("http://", "").split("/")[0].split(":")[0]
        if direct.startswith("www."):
            direct = direct[4:]
        if not is_banned_ats_domain(direct):
            return direct

    # 2. Check exact known domain key
    norm_key = re.sub(r"[^a-z0-9]", "", comp)
    if norm_key in KNOWN_DOMAINS:
        return KNOWN_DOMAINS[norm_key]

    # 3. Substring match in known domains (e.g. 'credclub' -> 'cred', 'swiggyindia' -> 'swiggy')
    for k, dom in KNOWN_DOMAINS.items():
        if len(k) >= 4 and (k in norm_key or (len(norm_key) >= 4 and norm_key in k)):
            return dom

    # 4. Fuzzy match with typo tolerance (e.g. 'mesho' -> 'meesho.com', 'swigy' -> 'swiggy.in')
    close_keys = difflib.get_close_matches(norm_key, KNOWN_DOMAINS.keys(), n=1, cutoff=0.68)
    if close_keys:
        return KNOWN_DOMAINS[close_keys[0]]

    # 5. Search in database for company domain from jobs (IGNORING ANY ATS DOMAINS!)
    async with get_db() as db:
        async with db.execute(
            """
            SELECT company_domain FROM jobs
            WHERE (LOWER(company) LIKE ? OR LOWER(company) LIKE ?)
              AND company_domain IS NOT NULL
            LIMIT 5
            """,
            (f"%{comp}%", f"%{norm_key}%"),
        ) as cursor:
            rows = await cursor.fetchall()
            for row in rows:
                cd = (row["company_domain"] or "").lower().strip()
                if cd and not is_banned_ats_domain(cd):
                    return cd

    # 6. Check company_contacts_cache
    async with get_db() as db:
        async with db.execute(
            "SELECT domain FROM company_contacts_cache WHERE LOWER(domain) NOT IN (SELECT value FROM json_each(?))",
            (json.dumps(list(BANNED_ATS_DOMAINS)),),
        ) as cursor:
            # Check domain similarity
            cache_rows = await cursor.fetchall()
            for cr in cache_rows:
                cd = (cr["domain"] or "").lower().strip()
                if norm_key in cd and not is_banned_ats_domain(cd):
                    return cd

    # 7. Live internet discovery for unknown companies
    live_domain = await fetch_live_company_domain(comp)
    if live_domain and not is_banned_ats_domain(live_domain):
        return live_domain

    # Fallback to standard .com
    return f"{norm_key}.com"


def check_mx_record_sync(domain: str) -> bool:
    """Checks if domain has active MX or A records via DNS with fast timeout and known domain support."""
    if not domain:
        return False

    dom_clean = domain.strip().lower()
    # Known domains are guaranteed to have active corporate mail
    if dom_clean in KNOWN_DOMAINS.values() or any(
        dom_clean == kd or dom_clean.endswith(f".{kd}") for kd in KNOWN_DOMAINS.values()
    ):
        return True

    # Real-time DNS check with short timeout
    prev_timeout = socket.getdefaulttimeout()
    try:
        socket.setdefaulttimeout(3.0)
        socket.gethostbyname(dom_clean)
        return True
    except Exception:
        return False
    finally:
        socket.setdefaulttimeout(prev_timeout)


async def check_domain_mx(domain: str) -> bool:
    return await asyncio.to_thread(check_mx_record_sync, domain)


async def get_company_student_positions(company: str) -> list[dict[str, Any]]:
    """Returns all positions open at this company specifically suitable for 3rd/4th year college students and freshers."""
    domain = await resolve_company_domain(company)
    norm_comp = company.strip().lower()

    async with get_db() as db:
        async with db.execute(
            """
            SELECT id, title, company, location, region, level, tracks_json, eligibility_tags_json, stipend_or_salary, apply_url, posted_at, discovered_at
            FROM jobs
            WHERE (company LIKE ? OR company_domain LIKE ? OR company LIKE ?)
              AND (level IN ('intern', 'fresher') OR eligibility_tags_json LIKE '%Batch%' OR eligibility_tags_json LIKE '%Year%')
            ORDER BY discovered_at DESC
            LIMIT 25
            """,
            (f"%{norm_comp}%", f"%{domain}%", f"%{norm_comp.replace(' ', '')}%"),
        ) as cursor:
            rows = await cursor.fetchall()
            positions: list[dict[str, Any]] = []
            for r in rows:
                tracks = json.loads(r["tracks_json"] or "[]")
                tags = json.loads(r["eligibility_tags_json"] or "[]")

                # Determine 3rd/4th year batch eligibility
                is_3rd_year = any("2027" in t or "3rd" in t.lower() for t in tags)
                is_4th_year = any("2026" in t or "4th" in t.lower() or "final" in t.lower() for t in tags)
                batch_text = "3rd & 4th Year Eligible"
                if is_3rd_year and not is_4th_year:
                    batch_text = "3rd Year (2027 Batch)"
                elif is_4th_year and not is_3rd_year:
                    batch_text = "4th Year / Final (2026 Batch)"
                elif r["level"] == "intern":
                    batch_text = "3rd / 4th Year (Internship)"
                else:
                    batch_text = "4th Year / Fresher (0-1 YOE)"

                positions.append({
                    "id": r["id"],
                    "title": r["title"],
                    "company": r["company"],
                    "level": r["level"],
                    "batch_eligibility": batch_text,
                    "location": r["location"],
                    "stipend_or_salary": r["stipend_or_salary"],
                    "tracks": tracks,
                    "eligibility_tags": tags,
                    "apply_url": r["apply_url"],
                    "posted_at": r["posted_at"] or r["discovered_at"],
                })
            return positions


async def detect_known_company_pattern(domain: str) -> str | None:
    """Inspects existing contacts from this company in our database to detect their exact email pattern."""
    async with get_db() as db:
        async with db.execute(
            "SELECT contacts_json FROM jobs WHERE company_domain LIKE ? OR apply_url LIKE ?",
            (f"%{domain}%", f"%{domain}%"),
        ) as cursor:
            rows = await cursor.fetchall()
            for r in rows:
                try:
                    contacts = json.loads(r["contacts_json"] or "[]")
                    for c in contacts:
                        if c.get("type") == "email" and domain in c.get("value", ""):
                            user_part = c["value"].split("@")[0].lower()
                            if "." in user_part:
                                return "first.last"
                            if "_" in user_part:
                                return "first_last"
                            return "first"
                except Exception:
                    pass
    return None


async def search_online_recruiter_signals(name: str, company: str, domain: str) -> list[dict[str, Any]]:
    """Probes public web search engines to discover any directly published recruiter email on the company domain."""
    import httpx
    first, last = clean_name(name)
    if not first:
        return []

    query = f'"{first} {last}" "@{domain}"'
    found_contacts: list[dict[str, Any]] = []

    try:
        async with httpx.AsyncClient(timeout=3.5, follow_redirects=True) as client:
            resp = await client.post(
                "https://lite.duckduckgo.com/lite/",
                data={"q": query},
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            if resp.status_code == 200:
                pattern = rf"\b([A-Za-z0-9._%+-]+@{re.escape(domain)})\b"
                matches = re.findall(pattern, resp.text, re.I)
                for email in set(matches):
                    em_lower = email.lower()
                    if not any(noise in em_lower for noise in ["noreply", "support", "jobs", "careers", "info", "help"]):
                        found_contacts.append({
                            "value": em_lower,
                            "type": "email",
                            "source": "Public Web Search",
                            "confidence": "verified",
                        })
    except Exception as e:
        logger.debug("Online recruiter search skipped: %s", e)

    return found_contacts


async def find_recruiter_contacts(name: str, company: str) -> RecruiterContactResult:
    """Predicts recruiter emails, verifies MX, inspects DB for known company email patterns, and fetches 3rd/4th year positions."""
    first, last = clean_name(name)
    domain = await resolve_company_domain(company)
    is_mx_valid = await check_domain_mx(domain)
    detected_pattern = await detect_known_company_pattern(domain)

    # Determine canonical company name
    canonical_company = company.strip().title()
    for k, dom in KNOWN_DOMAINS.items():
        if dom == domain:
            canonical_company = k.title()
            break

    # 1. Generate standard enterprise email permutations
    patterns: list[tuple[str, str, int]] = []
    if first and last:
        f_init = first[0]
        l_init = last[0]
        patterns = [
            (f"{first}.{last}@{domain}", "first.last", 96 if detected_pattern == "first.last" else 94),
            (f"{first}@{domain}", "first", 98 if detected_pattern == "first" else 90),
            (f"{first}{last}@{domain}", "firstlast", 85),
            (f"{f_init}{last}@{domain}", "flast", 80),
            (f"{first}_{last}@{domain}", "first_last", 75),
            (f"{first}.{l_init}@{domain}", "first.l", 70),
            (f"{last}.{first}@{domain}", "last.first", 65),
        ]
    elif first:
        patterns = [
            (f"{first}@{domain}", "first", 92),
            (f"{first}.hr@{domain}", "first.hr", 70),
            (f"{first}.recruiter@{domain}", "first.recruiter", 65),
        ]

    # Sort so highest confidence is first
    patterns.sort(key=lambda x: x[2], reverse=True)

    predicted_emails = [
        CandidateEmail(
            email=p[0],
            pattern=p[1],
            confidence=p[2],
            is_mx_valid=is_mx_valid,
            source="pattern_prediction",
            is_pattern_verified=(p[1] == detected_pattern),
        )
        for p in patterns
    ]

    verified_contacts: list[dict[str, Any]] = []
    phone_numbers: list[str] = []

    # 1. Check recruiter_contacts table for direct verified hiring emails (e.g. arshiawork22@gmail.com)
    verified_direct_emails: list[CandidateEmail] = []
    async with get_db() as db:
        comp_clean = company.strip().lower()
        async with db.execute(
            """
            SELECT recruiter_name, company_name, domain, email, phone, source, notes
            FROM recruiter_contacts
            WHERE (LOWER(recruiter_name) LIKE ? OR LOWER(recruiter_name) LIKE ?)
              AND (LOWER(company_name) LIKE ? OR LOWER(company_name) LIKE ? OR LOWER(company_name) = LOWER(?))
            """,
            (f"%{first}%", f"%{last}%" if last else f"%{first}%", f"%{comp_clean}%", f"%{domain.split('.')[0]}%", canonical_company),
        ) as cursor:
            contact_rows = await cursor.fetchall()
            for cr in contact_rows:
                v_email = cr["email"]
                verified_direct_emails.append(
                    CandidateEmail(
                        email=v_email,
                        pattern="direct_verified_hiring_email",
                        confidence=100,
                        is_mx_valid=True,
                        source=cr["source"] or "Verified Public Hiring Email",
                        is_pattern_verified=True,
                    )
                )
                verified_contacts.append({
                    "value": v_email,
                    "type": "email",
                    "source": cr["source"] or "Verified Public Hiring Email",
                    "confidence": "verified",
                })
                if cr["phone"] and cr["phone"] not in phone_numbers:
                    phone_numbers.append(cr["phone"])

    # Prepend direct verified hiring emails at index 0 (100% confidence)
    predicted_emails = verified_direct_emails + [
        p for p in predicted_emails if p.email not in [v.email for v in verified_direct_emails]
    ]

    # 2. Check public web search for any directly published recruiter email
    online_matches = await search_online_recruiter_signals(name, company, domain)
    for om in online_matches:
        if not any(vc["value"] == om["value"] for vc in verified_contacts):
            verified_contacts.append(om)
            # Prepend to predicted emails as verified public find
            predicted_emails.insert(
                0,
                CandidateEmail(
                    email=om["value"],
                    pattern="public_web_match",
                    confidence=99,
                    is_mx_valid=is_mx_valid,
                    source="public_web_search",
                    is_pattern_verified=True,
                ),
            )

    # 2. Query our internal database for verified contacts from existing postings
    async with get_db() as db:
        comp_query = f"%{company.strip()}%"
        async with db.execute(
            """
            SELECT contacts_json, title
            FROM jobs
            WHERE company LIKE ? OR company_domain LIKE ?
            """,
            (comp_query, f"%{domain}%"),
        ) as cursor:
            rows = await cursor.fetchall()
            for r in rows:
                try:
                    c_list = json.loads(r["contacts_json"] or "[]")
                    for c in c_list:
                        if c["type"] == "email":
                            verified_contacts.append({
                                "value": c["value"],
                                "type": "email",
                                "source": f"Job Posting ({r['title']})",
                                "confidence": "verified",
                            })
                        elif c["type"] == "phone":
                            if c["value"] not in phone_numbers:
                                phone_numbers.append(c["value"])
                except Exception:
                    pass

        # Check company_contacts_cache
        async with db.execute(
            "SELECT contacts_json FROM company_contacts_cache WHERE domain = ?",
            (domain,),
        ) as cursor:
            cache_row = await cursor.fetchone()
            if cache_row:
                try:
                    cached_items = json.loads(cache_row["contacts_json"] or "[]")
                    for ci in cached_items:
                        if ci.get("type") == "phone" and ci.get("value") not in phone_numbers:
                            phone_numbers.append(ci["value"])
                        elif ci.get("type") == "email":
                            verified_contacts.append({
                                "value": ci["value"],
                                "type": "email",
                                "source": "Company Careers Page",
                                "confidence": "verified",
                            })
                except Exception:
                    pass

    # 3. Retrieve all positions open specifically for 3rd/4th year college students and freshers
    student_positions = await get_company_student_positions(canonical_company)

    return RecruiterContactResult(
        name=name.title(),
        company=canonical_company,
        domain=domain,
        is_mx_valid=is_mx_valid,
        predicted_emails=predicted_emails,
        verified_contacts=verified_contacts,
        phone_numbers=phone_numbers,
        company_open_roles=student_positions,
    )


async def save_verified_recruiter_contact(
    recruiter_name: str,
    company_name: str,
    email: str,
    phone: str = "",
    source: str = "manual_google_search",
    notes: str = "",
) -> dict[str, Any]:
    """Persists a verified recruiter direct email discovered on Google or LinkedIn."""
    domain = await resolve_company_domain(company_name)
    async with get_db() as db:
        await db.execute(
            """
            INSERT INTO recruiter_contacts (recruiter_name, company_name, domain, email, phone, source, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(recruiter_name, company_name, email) DO UPDATE SET
                source = excluded.source,
                notes = excluded.notes
            """,
            (recruiter_name.strip().title(), company_name.strip().title(), domain, email.strip().lower(), phone.strip(), source, notes),
        )
        await db.commit()
    return {"status": "ok", "message": f"Saved {email} for {recruiter_name} at {company_name}"}
