from typing import Literal
from pydantic import BaseModel, Field


class ContactItem(BaseModel):
    type: Literal["email", "phone"]
    value: str
    source: str = "posting_body"
    confidence: Literal["high", "medium", "low", "verified"] = "high"


class RawJobPosting(BaseModel):
    external_id: str
    source: str
    company: str
    company_domain: str | None = None
    title: str
    location: str = "Unspecified"
    is_remote: bool = False
    apply_url: str
    description_html: str = ""
    description_text: str = ""
    posted_at: str | None = None
    raw_extra_emails: list[str] = Field(default_factory=list)


class ClassificationResult(BaseModel):
    level: Literal["intern", "fresher"]
    region: Literal["india", "remote_global"] = "india"
    tracks: list[str] = Field(default_factory=list)
    eligibility_tags: list[str] = Field(default_factory=list)
    relevance_score: int = 50
    stipend_or_salary: str | None = None


class JobSummary(BaseModel):
    id: int
    dedup_key: str
    external_id: str
    source: str
    company: str
    company_domain: str | None = None
    title: str
    location: str
    region: Literal["india", "remote_global"] = "india"
    is_remote: bool
    level: Literal["intern", "fresher"]
    tracks: list[str] = Field(default_factory=list)
    eligibility_tags: list[str] = Field(default_factory=list)
    relevance_score: int
    stipend_or_salary: str | None = None
    apply_url: str
    contacts: list[ContactItem] = Field(default_factory=list)
    has_contact: bool = False
    is_saved: bool = False
    is_applied: bool = False
    posted_at: str | None = None
    discovered_at: str


class JobDetail(JobSummary):
    description_text: str = ""


class JobStats(BaseModel):
    total_active: int = 0
    india_count: int = 0
    remote_global_count: int = 0
    intern_count: int = 0
    fresher_count: int = 0
    with_contact_count: int = 0
    last_24h_count: int = 0


class JobListResponse(BaseModel):
    items: list[JobSummary]
    total: int
    stats: JobStats


class JobPatch(BaseModel):
    is_saved: bool | None = None
    is_applied: bool | None = None


class SourceOut(BaseModel):
    id: int
    adapter: str
    identifier: str
    display_name: str
    poll_interval_sec: int
    enabled: bool
    last_etag: str | None = None
    last_polled_at: str | None = None
    last_status: str
    last_error: str | None = None
    jobs_found_count: int


class SourceCreate(BaseModel):
    adapter: str
    identifier: str
    display_name: str
    poll_interval_sec: int = 90


class SourcePatch(BaseModel):
    enabled: bool | None = None
    poll_interval_sec: int | None = None


class HealthResponse(BaseModel):
    status: str = "ok"
    db: str = "ok"
    sse_clients: int = 0
    sources_enabled: int = 0
    uptime_sec: int = 0
