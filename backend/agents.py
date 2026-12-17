"""LLM nodes and bounded tool-calling agents for PlacementDNA."""

import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI

from config import get_settings
from schemas import ExperienceDraft, FollowUpBatch, PrepPlan, QualityReport


def create_default_llm() -> ChatOpenAI:
    """Create the shared Grok (OpenAI-compatible) chat model from settings."""
    settings = get_settings()
    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.llm_api_key or "not-set",
        base_url=settings.llm_base_url,
        temperature=0,
    )


def compute_missing_essentials(draft: ExperienceDraft) -> list[str]:
    """Deterministically verify which essential fields are still missing."""
    missing = []
    if not draft.company:
        missing.append("company")
    if not draft.role:
        missing.append("role")
    if not draft.hiring_type or draft.hiring_type == "unknown":
        missing.append("hiring_type")
    if not draft.cycle:
        missing.append("cycle")
    if not draft.rounds and not draft.topics:
        missing.append("rounds_or_topics")
    return missing


def _run_bounded_tool_loop(
    llm: Any,
    tools: list,
    system_prompt: str,
    user_prompt: str,
    max_tool_rounds: int = 2,
) -> str:
    """Execute a bounded ReAct-style tool loop without unbounded recursion."""
    tool_map = {t.name: t for t in tools}
    bound_llm = llm
    if tools and hasattr(llm, "bind_tools"):
        bound_llm = llm.bind_tools(tools)

    messages: list = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
    for _ in range(max_tool_rounds):
        ai_msg = bound_llm.invoke(messages)
        messages.append(ai_msg)
        tool_calls = getattr(ai_msg, "tool_calls", None) or []
        if not tool_calls:
            return str(getattr(ai_msg, "content", ""))

        for call in tool_calls:
            tool_fn = tool_map.get(call["name"])
            if tool_fn is None:
                result = {"error": "Unknown tool"}
            else:
                result = tool_fn.invoke(call.get("args", {}))
            messages.append(
                ToolMessage(content=json.dumps(result, default=str), tool_call_id=call["id"])
            )

    final_msg = llm.invoke(messages)
    return str(getattr(final_msg, "content", ""))


# ---------------------------------------------------------------------------
# Graph A Nodes: Extraction, Agent 1 (Intake), Agent 2 (Evidence & Quality)
# ---------------------------------------------------------------------------

def extract_draft_node(state: dict, llm: Any) -> dict:
    """Source-grounded extraction from guided answers into ExperienceDraft."""
    answers_text = "\n".join(
        f"[{a['question_id']}]: {a['text']}" for a in state.get("raw_answers", [])
    )
    follow_ups = state.get("follow_up_answers", [])
    if follow_ups:
        answers_text += "\n[follow_up_answers]: " + " | ".join(follow_ups)

    prompt = (
        "Extract a structured interview experience draft from the answers below. "
        "Only state facts directly supported by the text, preserve exact quotes in "
        "evidence_excerpts with question_id, and return null/empty instead of guessing.\n\n"
        f"{answers_text}"
    )
    structured_llm = llm.with_structured_output(ExperienceDraft)
    draft: ExperienceDraft = structured_llm.invoke(prompt)
    draft.missing_essentials = compute_missing_essentials(draft)
    return {"draft": draft.model_dump()}


def intake_agent_node(state: dict, llm: Any, tools: list) -> dict:
    """Agent 1: Normalize company/topics and generate <=3 follow-up questions if needed."""
    draft = ExperienceDraft(**state["draft"])
    missing = compute_missing_essentials(draft)
    draft.missing_essentials = missing

    # Fast path: if nothing essential is missing, skip unnecessary tool calls.
    if not missing:
        return {
            "draft": draft.model_dump(),
            "follow_up_questions": [],
            "status": "ready_for_review",
        }

    # If we already asked one follow-up batch and essentials are still missing, mark incomplete.
    if state.get("follow_up_count", 0) >= 1:
        return {
            "draft": draft.model_dump(),
            "follow_up_questions": [],
            "status": "incomplete_draft",
        }

    _run_bounded_tool_loop(
        llm,
        tools,
        system_prompt="You are Agent 1 (Intake). Use tools only if needed to check company or topic names.",
        user_prompt=f"Draft company={draft.company}, missing={missing}",
        max_tool_rounds=1,
    )

    q_prompt = (
        f"Generate at most 3 concise follow-up questions to collect these missing fields: {missing}. "
        f"Current draft summary: {draft.public_summary or 'None'}"
    )
    batch: FollowUpBatch = llm.with_structured_output(FollowUpBatch).invoke(q_prompt)
    return {
        "draft": draft.model_dump(),
        "follow_up_questions": batch.questions[:3],
        "follow_up_count": state.get("follow_up_count", 0) + 1,
        "status": "needs_follow_up",
    }


def quality_agent_node(state: dict, llm: Any, tools: list) -> dict:
    """Agent 2: Inspect parallel privacy/duplicate checks and produce QualityReport."""
    draft = ExperienceDraft(**state["draft"])
    checks = state.get("parallel_checks", [])

    _run_bounded_tool_loop(
        llm,
        tools,
        system_prompt="You are Agent 2 (Evidence & Quality). Inspect duplicate candidates if needed.",
        user_prompt=f"Draft: {draft.model_dump_json()}\nChecks: {json.dumps(checks)}",
        max_tool_rounds=2,
    )

    q_prompt = (
        "Produce a QualityReport for this experience draft given the parallel check results.\n"
        f"Draft: {draft.model_dump_json()}\nChecks: {json.dumps(checks)}"
    )
    report: QualityReport = llm.with_structured_output(QualityReport).invoke(q_prompt)
    return {"quality": report.model_dump(), "status": "ready_for_review"}


# ---------------------------------------------------------------------------
# Graph B Nodes: Agent 3 (Preparation) & Repair
# ---------------------------------------------------------------------------

def preparation_agent_node(state: dict, llm: Any, tools: list) -> dict:
    """Agent 3: Build a personalized, cited PrepPlan from company evidence."""
    evidence = state.get("parallel_evidence", [])
    valid_ids: list[int] = []
    for item in evidence:
        valid_ids.extend(item.get("experience_ids", []))
    valid_ids = sorted(set(valid_ids))

    if not valid_ids:
        return {
            "valid_experience_ids": [],
            "plan": PrepPlan(
                tasks=[],
                sample_size=0,
                is_generic_fallback=True,
                notes="No published senior experiences found for this company yet.",
            ).model_dump(),
        }

    _run_bounded_tool_loop(
        llm,
        tools,
        system_prompt="You are Agent 3 (Preparation). Gather topic resources or extra evidence if helpful.",
        user_prompt=(
            f"Company ID={state['company_id']}, role={state['target_role']}, "
            f"weak_topics={state.get('weak_topics', [])}, daily_hours={state['daily_hours']}"
        ),
        max_tool_rounds=2,
    )

    plan_prompt = (
        f"Create a PrepPlan for role={state['target_role']} before {state['interview_date']}. "
        f"Daily budget: {int(state['daily_hours'] * 60)} mins/day. "
        f"Weak topics to prioritize: {state.get('weak_topics', [])}. "
        f"Only cite experience IDs from this valid set: {valid_ids}.\n"
        f"Evidence: {json.dumps(evidence)}"
    )
    plan: PrepPlan = llm.with_structured_output(PrepPlan).invoke(plan_prompt)
    plan.sample_size = len(valid_ids)
    return {"valid_experience_ids": valid_ids, "plan": plan.model_dump()}


def repair_plan_node(state: dict, llm: Any) -> dict:
    """Repair invalid citations or over-budget daily durations once."""
    plan_dict = state["plan"]
    errors = state.get("validation_errors", [])
    valid_ids = state.get("valid_experience_ids", [])

    prompt = (
        f"Fix these validation errors in the PrepPlan: {errors}. "
        f"Only use cited_experience_ids from {valid_ids} and respect {int(state['daily_hours'] * 60)} mins/day.\n"
        f"Plan: {json.dumps(plan_dict)}"
    )
    repaired: PrepPlan = llm.with_structured_output(PrepPlan).invoke(prompt)
    repaired.sample_size = len(valid_ids)
    return {
        "plan": repaired.model_dump(),
        "repair_attempts": state.get("repair_attempts", 0) + 1,
    }
