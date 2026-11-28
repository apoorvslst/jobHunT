from app.services.contact_extractor import extract_contacts


def test_extract_mailto_link():
    html = '<p>To apply, email your resume to <a href="mailto:careers@startup.io?subject=Internship">our team</a>.</p>'
    contacts = extract_contacts(html=html, text="To apply, email your resume to careers@startup.io.")
    assert len(contacts) >= 1
    assert any(c.type == "email" and c.value == "careers@startup.io" for c in contacts)


def test_extract_deobfuscated_email():
    text = "Send your GitHub profile to hiring [at] innovative [dot] ai for fast screening."
    contacts = extract_contacts(html="", text=text)
    assert any(c.type == "email" and c.value == "hiring@innovative.ai" for c in contacts)


def test_filter_noise_and_noreply():
    text = "Automated email: noreply@company.com. For questions contact jobs@company.com or privacy@company.com."
    contacts = extract_contacts(html="", text=text)
    emails = [c.value for c in contacts if c.type == "email"]
    assert "jobs@company.com" in emails
    assert "noreply@company.com" not in emails
    assert "privacy@company.com" not in emails


def test_extract_whatsapp_phone_number():
    text = "Direct founder WhatsApp: +91 98765 43210. Drop your portfolio link."
    contacts = extract_contacts(html="", text=text)
    phones = [c.value for c in contacts if c.type == "phone"]
    assert len(phones) >= 1
    assert any("+91 98765 43210" in p or "+919876543210" in p.replace(" ", "") for p in phones)


def test_ignore_years_and_job_ids_as_phones():
    text = "Reference Job ID: 20262027. Batch 2025-2026. Salary: $120,000 - $140,000."
    contacts = extract_contacts(html="", text=text)
    phones = [c.value for c in contacts if c.type == "phone"]
    assert len(phones) == 0
