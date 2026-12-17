"""Shared pytest fixtures and deterministic FakeLLM for offline testing."""

import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

# Ensure backend/ is importable when running pytest from repo root or backend/
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import create_app
from schemas import (
    EvidenceExcerpt,
    ExperienceDraft,
    FollowUpBatch,
    PrepPlan,
    PrepTask,
    QualityReport,
    RoundItem,
)


class _StructuredRunner:
    def __init__(self, schema: Any, handler: Any):
        self.schema = schema
        self.handler = handler

    def invoke(self, prompt: Any, **kwargs) -> Any:
        return self.handler(self.schema, str(prompt))


class FakeLLM:
    """Deterministic fake LLM supporting with_structured_output and bind_tools."""

    def __init__(self, mode: str = "valid"):
        # mode: "valid" | "missing_once" | "always_missing" | "bad_plan_once" | "always_bad_plan"
        self.mode = mode
        self.plan_calls = 0

    def bind_tools(self, tools: list) -> "FakeLLM":
        return self

    def invoke(self, messages: Any, **kwargs) -> AIMessage:
        return AIMessage(content="ok", tool_calls=[])

    def with_structured_output(self, schema: Any) -> _StructuredRunner:
        return _StructuredRunner(schema, self._handle_structured)

    def _handle_structured(self, schema: Any, prompt: str) -> Any:
        if schema is ExperienceDraft:
            has_follow_up = "[follow_up_answers]:" in prompt
            if self.mode == "always_missing" or (self.mode == "missing_once" and not has_follow_up):
                return ExperienceDraft(
                    company="TCS",
                    role=None,
                    hiring_type=None,
                    cycle=None,
                    rounds=[],
                    topics=["DSA"],
                    public_summary="Applied to TCS.",
                    evidence_excerpts=[EvidenceExcerpt(question_id="q1_company_role", quote="TCS")],
                )
            return ExperienceDraft(
                company="TCS",
                role="SDE",
                hiring_type="on_campus",
                cycle="2025-2026",
                rounds=[RoundItem(round_order=1, round_type="Technical", topics=["DSA", "SQL"], notes="2 coding questions")],
                topics=["DSA", "SQL"],
                resources=["Striver A2Z"],
                advice="Focus on SQL joins and arrays.",
                public_summary="TCS on-campus SDE interview with 1 technical round.",
                evidence_excerpts=[
                    EvidenceExcerpt(question_id="q1_company_role", quote="TCS SDE on-campus 2025-2026")
                ],
            )

        if schema is FollowUpBatch:
            return FollowUpBatch(
                questions=[
                    "Which role did you interview for?",
                    "Was it on-campus or off-campus, and which cycle?",
                ]
            )

        if schema is QualityReport:
            return QualityReport(
                duplicate_ids=[],
                flags=[],
                suggested_edits=[],
                review_status="ready",
            )

        if schema is PrepPlan:
            self.plan_calls += 1
            if self.mode == "always_bad_plan" or (self.mode == "bad_plan_once" and self.plan_calls == 1):
                # Deliberately invalid: non-existent experience ID 9999 and 600 mins > budget
                return PrepPlan(
                    tasks=[
                        PrepTask(
                            day_index=1,
                            topic="SQL",
                            task_text="Practice SQL joins",
                            duration_mins=480,
                            cited_experience_ids=[9999],
                        ),
                        PrepTask(
                            day_index=1,
                            topic="DSA",
                            task_text="Practice arrays",
                            duration_mins=200,
                            cited_experience_ids=[9999],
                        ),
                    ],
                    sample_size=1,
                )
            return PrepPlan(
                tasks=[
                    PrepTask(
                        day_index=1,
                        topic="SQL",
                        task_text="Practice SQL joins and indexing",
                        duration_mins=60,
                        cited_experience_ids=[1],
                    )
                ],
                sample_size=1,
                is_generic_fallback=False,
                notes="Prioritized SQL based on weak topics.",
            )

        raise ValueError(f"Unsupported schema in FakeLLM: {schema}")


@pytest.fixture()
def temp_db_paths(tmp_path, monkeypatch):
    app_db = str(tmp_path / "app.db")
    ckpt_db = str(tmp_path / "checkpoints.db")
    monkeypatch.setenv("DATABASE_PATH", app_db)
    monkeypatch.setenv("CHECKPOINT_PATH", ckpt_db)
    monkeypatch.setenv("AUTH_SECRET", "test-secret")
    return app_db, ckpt_db


@pytest.fixture()
def client(temp_db_paths):
    fake_llm = FakeLLM(mode="valid")
    app = create_app(llm=fake_llm, transcriber=lambda path: "TCS SDE on-campus 2025-2026")
    with TestClient(app) as c:
        yield c
