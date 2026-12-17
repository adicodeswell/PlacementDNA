"""LangGraph workflow builders for Graph A (Contribution) and Graph B (Preparation)."""

import re
from collections import defaultdict
from typing import Any, Optional

from langgraph.graph import END, START, StateGraph

import db
from agents import (
    create_default_llm,
    extract_draft_node,
    intake_agent_node,
    preparation_agent_node,
    quality_agent_node,
    repair_plan_node,
)
from schemas import ExperienceDraft, PrepPlan, PrepTask
from state import ContributionState, PreparationState
from tools import build_tools

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\b\d{10}\b")


# ---------------------------------------------------------------------------
# Graph A: Experience Contribution
# ---------------------------------------------------------------------------

def build_contribution_graph(
    db_path: str,
    llm: Optional[Any] = None,
    checkpointer: Optional[Any] = None,
):
    """Build and compile Graph A (Extraction -> Intake -> Parallel Checks -> Quality)."""
    model = llm or create_default_llm()
    role_tools = build_tools(db_path)

    def extract(state: ContributionState) -> dict:
        return extract_draft_node(state, model)

    def intake(state: ContributionState) -> dict:
        return intake_agent_node(state, model, role_tools["intake"])

    def route_after_intake(state: ContributionState) -> str:
        status = state.get("status")
        if status in ("needs_follow_up", "incomplete_draft"):
            return "stop"
        return "checks"

    def privacy_check(state: ContributionState) -> dict:
        """Deterministic PII check (emails/phones) before preview."""
        draft = ExperienceDraft(**state["draft"])
        text = f"{draft.public_summary} {draft.advice or ''}"
        flags = []
        if EMAIL_RE.search(text):
            flags.append("Possible email address detected; remove before publishing.")
        if PHONE_RE.search(text):
            flags.append("Possible phone number detected; remove before publishing.")
        return {"parallel_checks": [{"type": "privacy", "flags": flags}]}

    def duplicate_lookup(state: ContributionState) -> dict:
        """Deterministic FTS5 lookup for similar published reports."""
        draft = ExperienceDraft(**state["draft"])
        query = f"{draft.role or ''} {' '.join(draft.topics)} {draft.public_summary}"
        with db.get_session(db_path) as session:
            matches = db.search_experiences_fts(
                session, query, company_name=draft.company, limit=3
            )
            return {"parallel_checks": [{"type": "duplicates", "matches": matches}]}

    def quality(state: ContributionState) -> dict:
        return quality_agent_node(state, model, role_tools["quality"])

    g = StateGraph(ContributionState)
    g.add_node("extract_draft", extract)
    g.add_node("intake_agent", intake)
    g.add_node("privacy_check", privacy_check)
    g.add_node("duplicate_lookup", duplicate_lookup)
    g.add_node("quality_agent", quality)

    def should_run_duplicate_lookup(state: ContributionState) -> str:
        if route_after_intake(state) == "checks":
            return "run"
        return "skip"

    g.add_edge(START, "extract_draft")
    g.add_edge("extract_draft", "intake_agent")
    g.add_conditional_edges(
        "intake_agent",
        route_after_intake,
        {"stop": END, "checks": "privacy_check"},
    )
    g.add_conditional_edges(
        "intake_agent",
        should_run_duplicate_lookup,
        {"run": "duplicate_lookup", "skip": END},
    )
    g.add_edge(["privacy_check", "duplicate_lookup"], "quality_agent")
    g.add_edge("quality_agent", END)

    return g.compile(checkpointer=checkpointer)


# ---------------------------------------------------------------------------
# Graph B: Preparation Planning
# ---------------------------------------------------------------------------

def build_preparation_graph(db_path: str, llm: Optional[Any] = None):
    """Build and compile Graph B (Parallel SQL/FTS5 -> Agent 3 -> Validate/Repair)."""
    model = llm or create_default_llm()
    role_tools = build_tools(db_path)

    def fetch_company_stats(state: PreparationState) -> dict:
        with db.get_session(db_path) as session:
            intel = db.get_company_intelligence(session, state["company_id"])
            if not intel:
                return {"parallel_evidence": [{"type": "stats", "sample_size": 0, "experience_ids": []}]}
            return {
                "parallel_evidence": [
                    {
                        "type": "stats",
                        "sample_size": intel.sample_size,
                        "topic_frequencies": [tf.model_dump() for tf in intel.topic_frequencies],
                        "experience_ids": [e.id for e in intel.experiences],
                    }
                ]
            }

    def fetch_published_evidence(state: PreparationState) -> dict:
        with db.get_session(db_path) as session:
            query = f"{state['target_role']} {' '.join(state.get('weak_topics', []))}"
            matches = db.search_experiences_fts(session, query, limit=6)
            return {
                "parallel_evidence": [
                    {
                        "type": "fts_evidence",
                        "matches": matches,
                        "experience_ids": [m["id"] for m in matches],
                    }
                ]
            }

    def prep_agent(state: PreparationState) -> dict:
        return preparation_agent_node(state, model, role_tools["preparation"])

    def validate_plan(state: PreparationState) -> dict:
        plan = PrepPlan(**state["plan"])
        valid_ids = set(state.get("valid_experience_ids", []))
        errors: list[str] = []

        if plan.is_generic_fallback:
            return {"is_valid": True, "validation_errors": []}

        daily_budget_mins = int(state["daily_hours"] * 60)
        day_totals: dict[int, int] = defaultdict(int)
        for task in plan.tasks:
            day_totals[task.day_index] += task.duration_mins
            bad_ids = [cid for cid in task.cited_experience_ids if cid not in valid_ids]
            if bad_ids:
                errors.append(f"Invalid cited_experience_ids {bad_ids} on day {task.day_index}")

        for day, total in day_totals.items():
            if total > daily_budget_mins:
                errors.append(f"Day {day} exceeds budget ({total} > {daily_budget_mins} mins)")

        return {"is_valid": len(errors) == 0, "validation_errors": errors}

    def route_after_validation(state: PreparationState) -> str:
        if state.get("is_valid"):
            return "done"
        if state.get("repair_attempts", 0) < 1:
            return "repair"
        return "fallback"

    def repair(state: PreparationState) -> dict:
        return repair_plan_node(state, model)

    def fallback_plan(state: PreparationState) -> dict:
        budget = min(int(state["daily_hours"] * 60), 120)
        topics = state.get("weak_topics") or ["DSA", "SQL & Databases"]
        tasks = [
            PrepTask(
                day_index=i + 1,
                topic=topic,
                task_text=f"Review core {topic} concepts and solve practice problems",
                duration_mins=max(30, budget // len(topics)),
                cited_experience_ids=[],
            )
            for i, topic in enumerate(topics)
        ]
        return {
            "plan": PrepPlan(
                tasks=tasks,
                sample_size=len(state.get("valid_experience_ids", [])),
                is_generic_fallback=True,
                notes="Fallback generic plan generated because cited validation failed.",
            ).model_dump()
        }

    g = StateGraph(PreparationState)
    g.add_node("fetch_company_stats", fetch_company_stats)
    g.add_node("fetch_published_evidence", fetch_published_evidence)
    g.add_node("preparation_agent", prep_agent)
    g.add_node("validate_plan", validate_plan)
    g.add_node("repair_plan", repair)
    g.add_node("fallback_plan", fallback_plan)

    g.add_edge(START, "fetch_company_stats")
    g.add_edge(START, "fetch_published_evidence")
    g.add_edge(["fetch_company_stats", "fetch_published_evidence"], "preparation_agent")
    g.add_edge("preparation_agent", "validate_plan")
    g.add_conditional_edges(
        "validate_plan",
        route_after_validation,
        {"done": END, "repair": "repair_plan", "fallback": "fallback_plan"},
    )
    g.add_edge("repair_plan", "validate_plan")
    g.add_edge("fallback_plan", END)

    return g.compile()
