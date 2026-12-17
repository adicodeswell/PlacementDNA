"""Explicit Pydantic data contracts for API boundaries, extraction, and planning."""

from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Auth & Users
# ---------------------------------------------------------------------------

class UserCreate(BaseModel):
    email: str
    name: str
    password: str = Field(min_length=6)
    role: Literal["senior", "junior"]
    batch_year: int = Field(ge=2015, le=2035)


class UserLogin(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: Literal["senior", "junior"]
    can_contribute: bool
    batch_year: int


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------------------------------------------------------------------
# Graph A: Senior Experience Contribution
# ---------------------------------------------------------------------------

class AnswerItem(BaseModel):
    """Single guided-form answer, retaining question_id for provenance."""

    question_id: Literal["q1_company_role", "q2_rounds", "q3_topics", "q4_resources", "q5_other"]
    text: str


class DraftRequest(BaseModel):
    """Request to start or resume a contribution draft."""

    draft_id: Optional[str] = None
    consent_given: bool = False
    answers: list[AnswerItem] = Field(default_factory=list)
    follow_up_answers: list[str] = Field(default_factory=list)


class RoundItem(BaseModel):
    round_order: int = Field(ge=1)
    round_type: str
    topics: list[str] = Field(default_factory=list)
    notes: str = ""


class EvidenceExcerpt(BaseModel):
    """Source-grounded quote linking extracted facts back to the senior's answer."""

    question_id: str
    quote: str


class ExperienceDraft(BaseModel):
    """Structured draft produced by source-grounded LLM extraction."""

    company: Optional[str] = None
    role: Optional[str] = None
    hiring_type: Optional[Literal["on_campus", "off_campus", "internship", "ppo", "unknown"]] = None
    cycle: Optional[str] = None
    rounds: list[RoundItem] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    resources: list[str] = Field(default_factory=list)
    advice: Optional[str] = None
    public_summary: str = ""
    evidence_excerpts: list[EvidenceExcerpt] = Field(default_factory=list)
    missing_essentials: list[str] = Field(default_factory=list)


class FollowUpBatch(BaseModel):
    """At most 3 targeted questions when essential details are missing."""

    questions: list[str] = Field(default_factory=list, max_length=3)


class QualityReport(BaseModel):
    """Output of Agent 2 (Evidence & Quality)."""

    duplicate_ids: list[int] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    suggested_edits: list[str] = Field(default_factory=list)
    review_status: Literal["ready", "needs_revision", "uncertain"] = "ready"


class DraftResponse(BaseModel):
    draft_id: str
    thread_id: str
    status: Literal["needs_follow_up", "ready_for_review", "incomplete_draft"]
    follow_up_questions: list[str] = Field(default_factory=list)
    draft: ExperienceDraft
    quality: Optional[QualityReport] = None


class PublishRequest(BaseModel):
    """Confirmed preview edits + idempotency key for atomic publishing."""

    idempotency_key: str = Field(min_length=4)
    consent_given: bool
    draft: ExperienceDraft


class ExperienceUpdateRequest(BaseModel):
    public_summary: Optional[str] = None
    advice: Optional[str] = None


class FlagRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ExperienceOut(BaseModel):
    id: int
    company: str
    role: str
    hiring_type: str
    cycle: str
    status: str
    public_summary: str
    advice: Optional[str] = None
    rounds: list[RoundItem] = Field(default_factory=list)
    evidence_excerpts: list[EvidenceExcerpt] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Explore & Company Intelligence (Deterministic SQL)
# ---------------------------------------------------------------------------

class CompanySummary(BaseModel):
    id: int
    name: str
    report_count: int


class TopicFrequency(BaseModel):
    topic: str
    count: int


class CompanyIntelligence(BaseModel):
    company_id: int
    company_name: str
    sample_size: int
    roles: list[str] = Field(default_factory=list)
    cycles: list[str] = Field(default_factory=list)
    topic_frequencies: list[TopicFrequency] = Field(default_factory=list)
    experiences: list[ExperienceOut] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Graph B: Junior Preparation Planning
# ---------------------------------------------------------------------------

class PlanRequest(BaseModel):
    company_id: int
    target_role: str
    interview_date: str  # ISO date YYYY-MM-DD
    daily_hours: float = Field(gt=0, le=16)
    weak_topics: list[str] = Field(default_factory=list)


class PrepTask(BaseModel):
    id: Optional[int] = None
    day_index: int = Field(ge=1)
    topic: str
    task_text: str
    duration_mins: int = Field(ge=10, le=480)
    cited_experience_ids: list[int] = Field(default_factory=list)
    completed: bool = False


class PrepPlan(BaseModel):
    tasks: list[PrepTask] = Field(default_factory=list)
    sample_size: int = 0
    is_generic_fallback: bool = False
    notes: str = ""


class PlanOut(BaseModel):
    id: int
    company_id: int
    target_role: str
    interview_date: str
    needs_refresh: bool
    sample_size: int
    is_generic_fallback: bool
    notes: str
    tasks: list[PrepTask] = Field(default_factory=list)


class TaskProgressUpdate(BaseModel):
    completed: bool
