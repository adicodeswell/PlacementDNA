"""LangGraph state schemas and reducers for Graph A and Graph B."""

from operator import add
from typing import Annotated, Optional, TypedDict


class ContributionState(TypedDict, total=False):
    """State for Graph A (Senior Experience Contribution)."""

    user_id: int
    draft_id: str
    raw_answers: list[dict]
    follow_up_answers: list[str]
    follow_up_count: int
    follow_up_questions: list[str]
    draft: Optional[dict]
    # Parallel fan-out reducer: merges privacy/schema check + FTS5 duplicate lookup
    parallel_checks: Annotated[list[dict], add]
    quality: Optional[dict]
    status: str  # "needs_follow_up" | "ready_for_review" | "incomplete_draft"


class PreparationState(TypedDict, total=False):
    """State for Graph B (Junior Preparation Planning)."""

    user_id: int
    company_id: int
    target_role: str
    interview_date: str
    daily_hours: float
    weak_topics: list[str]
    # Parallel fan-out reducer: merges deterministic SQL stats + FTS5 evidence
    parallel_evidence: Annotated[list[dict], add]
    valid_experience_ids: list[int]
    plan: Optional[dict]
    is_valid: bool
    validation_errors: list[str]
    repair_attempts: int
