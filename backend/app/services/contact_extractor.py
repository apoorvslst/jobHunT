import re
from urllib.parse import unquote, urlparse
from bs4 import BeautifulSoup
import phonenumbers
from phonenumbers import PhoneNumberMatcher, PhoneNumberFormat

from app.models import ContactItem

EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,10}\b")

OBFUSCATED_AT_RE = re.compile(
    r"\s*(?:\[at\]|\(at\)|\{at\}|\s+AT\s+)\s*", re.I
)
OBFUSCATED_DOT_RE = re.compile(
    r"\s*(?:\[dot\]|\(dot\)|\{dot\}|\s+DOT\s+)\s*", re.I
)

EMAIL_NOISE_LOCAL = {
    "noreply", "no-reply", "donotreply", "do-not-reply", "privacy", "legal",
    "dmca", "abuse", "billing", "support", "accessibility", "accommodation",
    "eeo", "unsubscribe", "bounce", "postmaster", "mailer-daemon", "info"
}

EMAIL_NOISE_DOMAINS = {
    "example.com", "test.com", "sentry.io", "wixpress.com", "w3.org",
    "schema.org", "github.com", "greenhouse.io", "lever.co", "ashbyhq.com",
    "smartrecruiters.com"
}

ASSET_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".svg", ".webp", ".gif", ".css", ".js", ".ico", ".woff", ".woff2"
)

RECRUITER_KEYWORDS = (
    "recruit", "talent", "career", "hiring", "jobs", "hr", "intern", "campus", "founder", "people", "hello"
)

PHONE_CUE_RE = re.compile(
    r"(?:call|phone|tel|mobile|whatsapp|contact|reach(?:\s*out)?(?:\s*to|\s*me)?(?:\s*at|\s*on)?|ph)[:\s-]{1,10}",
    re.I
)


def deobfuscate_text(text: str) -> str:
    """Replaces common anti-scraping obfuscations e.g. name [at] domain [dot] com."""
    t = OBFUSCATED_AT_RE.sub("@", text)
    t = OBFUSCATED_DOT_RE.sub(".", t)
    return t


def is_valid_email(email: str) -> bool:
    clean = email.strip().lower()
    if any(clean.endswith(ext) for ext in ASSET_EXTENSIONS):
        return False
    if "@" not in clean:
        return False
    local, _, domain = clean.partition("@")
    if not local or not domain or "." not in domain:
        return False
    if local in EMAIL_NOISE_LOCAL or any(local.startswith(n) for n in ["noreply", "no-reply", "donotreply"]):
        return False
    if domain in EMAIL_NOISE_DOMAINS:
        return False
    if len(domain.split(".")[-1]) < 2:
        return False
    return True


def email_priority_score(email: str) -> int:
    local = email.lower().split("@")[0]
    score = 0
    for kw in RECRUITER_KEYWORDS:
        if kw in local:
            score += 10
    return score


def extract_contacts(
    html: str = "",
    text: str = "",
) -> list[ContactItem]:
    """Extracts verified recruiter email addresses and phone numbers from HTML and text."""
    found_contacts: list[ContactItem] = []
    seen_values: set[str] = set()

    # 1. HTML mailto: and tel: pass (High confidence)
    if html:
        try:
            soup = BeautifulSoup(html, "lxml")
            for a_tag in soup.find_all("a", href=True):
                href = a_tag["href"].strip()
                if href.lower().startswith("mailto:"):
                    raw_email = href[7:].split("?")[0].strip()
                    raw_email = unquote(raw_email).strip().lower()
                    if is_valid_email(raw_email) and raw_email not in seen_values:
                        seen_values.add(raw_email)
                        found_contacts.append(
                            ContactItem(
                                type="email",
                                value=raw_email,
                                source="mailto",
                                confidence="high",
                            )
                        )
                elif href.lower().startswith("tel:"):
                    raw_tel = href[4:].split("?")[0].strip()
                    try:
                        parsed = phonenumbers.parse(raw_tel, None)
                        if phonenumbers.is_possible_number(parsed) and phonenumbers.is_valid_number(parsed):
                            formatted = phonenumbers.format_number(parsed, PhoneNumberFormat.INTERNATIONAL)
                            if formatted not in seen_values:
                                seen_values.add(formatted)
                                found_contacts.append(
                                    ContactItem(
                                        type="phone",
                                        value=formatted,
                                        source="tel",
                                        confidence="high",
                                    )
                                )
                    except Exception:
                        pass
        except Exception:
            pass

    # 2. De-obfuscate plain text
    combined_text = f"{text}\n{deobfuscate_text(text)}"

    # 3. Email Extraction on plain text
    raw_emails = EMAIL_RE.findall(combined_text)
    for raw in raw_emails:
        clean = raw.strip().lower()
        if is_valid_email(clean) and clean not in seen_values:
            seen_values.add(clean)
            found_contacts.append(
                ContactItem(
                    type="email",
                    value=clean,
                    source="posting_body",
                    confidence="high",
                )
            )

    # 4. Phone Extraction with context-guard to avoid salaries, years, job IDs
    for region in ["IN", "US", "GB"]:
        try:
            for match in PhoneNumberMatcher(combined_text, region):
                num_obj = match.number
                if not phonenumbers.is_valid_number(num_obj):
                    continue

                # Context check: if no explicit '+' in raw text, check if preceded by a phone/contact cue
                raw_snippet = match.raw_string
                has_plus = "+" in raw_snippet
                is_cued = False

                if not has_plus:
                    start_pos = max(0, match.start - 45)
                    preceding = combined_text[start_pos : match.start]
                    if PHONE_CUE_RE.search(preceding):
                        is_cued = True

                if has_plus or is_cued:
                    formatted = phonenumbers.format_number(num_obj, PhoneNumberFormat.INTERNATIONAL)
                    # Guard against repeated digits like +91 0000000000 or year ranges
                    digits_only = re.sub(r"\D", "", formatted)
                    if len(set(digits_only)) > 3 and formatted not in seen_values:
                        seen_values.add(formatted)
                        found_contacts.append(
                            ContactItem(
                                type="phone",
                                value=formatted,
                                source="posting_body",
                                confidence="high" if has_plus else "medium",
                            )
                        )
        except Exception:
            pass

    # Sort contacts so high priority recruiter emails appear first
    def sort_key(item: ContactItem) -> int:
        if item.type == "email":
            return -100 - email_priority_score(item.value)
        return -50

    found_contacts.sort(key=sort_key)
    return found_contacts
