"""Domain models shared by the agents, the API and the eval harness."""

from typing import Literal

from pydantic import BaseModel, Field


class RoleSpec(BaseModel):
    """Structured hiring brief produced by the intake agent."""

    title: str = Field(description="Primary job title to hire for, e.g. 'Backend Engineer'.")
    company_name: str | None = Field(default=None, description="The hiring company, if named.")
    title_variants: list[str] = Field(
        default_factory=list,
        description="Other titles a good candidate might currently hold, e.g. 'Software Engineer'.",
    )
    must_have_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    country: str | None = Field(default=None, description="Full country name, e.g. 'India'.")
    cities: list[str] = Field(
        default_factory=list,
        description="Acceptable cities, including common spelling variants (Bengaluru, Bangalore).",
    )
    min_years_experience: int | None = None
    max_years_experience: int | None = None
    remote_ok: bool = False
    salary_band: str | None = Field(default=None, description="As stated by the hiring manager.")
    exclude_companies: list[str] = Field(default_factory=list)
    summary: str = Field(description="One-paragraph plain-language summary of the role.")
    open_questions: list[str] = Field(
        default_factory=list,
        description="Questions to ask the hiring manager when the brief is ambiguous or incomplete.",
    )


class Role(BaseModel):
    title: str | None = None
    company: str | None = None
    company_domain: str | None = None
    start_date: str | None = None
    end_date: str | None = None


class School(BaseModel):
    school: str | None = None
    degree: str | None = None
    field_of_study: str | None = None


class Candidate(BaseModel):
    """A sourced person, normalised from the data provider's raw profile."""

    source: Literal["crustdata", "demo"] = "crustdata"
    source_id: str
    name: str
    headline: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    current_roles: list[Role] = Field(default_factory=list)
    past_roles: list[Role] = Field(default_factory=list)
    education: list[School] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    years_of_experience: float | None = None
    github_login: str | None = None
    website_url: str | None = None


class SearchResult(BaseModel):
    candidates: list[Candidate]
    total_count: int | None = None
    next_cursor: str | None = None
    credits_used: float | None = None
    from_cache: bool = False


# ---------------------------------------------------------------- research

class Evidence(BaseModel):
    """One source document about a candidate. Screening may only cite these."""

    id: str  # "E1", "E2", ... unique within one candidate
    source: Literal["crustdata_profile", "github", "website"]
    url: str | None = None
    title: str
    text: str


# ---------------------------------------------------------------- screening

Verdict = Literal["met", "partial", "not_evidenced"]


class Criterion(BaseModel):
    id: str  # "C1", ...
    kind: Literal["must_have", "nice_to_have", "experience", "location"]
    description: str
    weight: float


class CriterionAssessment(BaseModel):
    criterion_id: str
    verdict: Verdict
    evidence_ids: list[str] = Field(
        description="IDs of the evidence items that support this verdict. Required for met/partial."
    )
    reasoning: str = Field(description="One sentence explaining the verdict.")


class Claim(BaseModel):
    text: str = Field(description="A specific, checkable statement about the candidate.")
    evidence_ids: list[str]


class ScreeningOutput(BaseModel):
    """What the screening model returns for one candidate."""

    assessments: list[CriterionAssessment]
    strengths: list[Claim] = Field(description="2-4 standout strengths, each tied to evidence.")
    concerns: list[str] = Field(description="Gaps or risks a recruiter should probe in a call.")
    summary: str = Field(description="Two sentences a hiring manager can read at a glance.")


# ---------------------------------------------------------------- fact-check

class CheckItem(BaseModel):
    claim_id: str
    verdict: Literal["supported", "unsupported", "contradicted"]
    reason: str


class FactCheckOutput(BaseModel):
    results: list[CheckItem]


# ---------------------------------------------------------------- results

class ScreenedCandidate(BaseModel):
    candidate: Candidate
    evidence: list[Evidence]
    assessments: list[CriterionAssessment]
    strengths: list[Claim]
    concerns: list[str]
    summary: str
    score: float  # 0-100, computed in code from verified assessments, never by the model
    claims_total: int
    claims_supported: int
    removed_claims: list[str] = Field(default_factory=list)
    error: str | None = None


class OutreachDraft(BaseModel):
    subject: str
    body: str


class OutreachRecord(BaseModel):
    id: str
    run_id: str
    candidate_id: str
    candidate_name: str
    subject: str
    body: str
    status: Literal["pending_approval", "approved", "sent", "rejected", "send_failed"]
    note: str | None = None
