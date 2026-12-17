"""Tests for LangGraph Graph A (Contribution) and Graph B (Preparation)."""

import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver

import auth
import db
from graphs import build_contribution_graph, build_preparation_graph
from schemas import EvidenceExcerpt, ExperienceDraft, RoundItem
from tests.conftest import FakeLLM


def test_graph_a_complete_and_follow_up_resume(temp_db_paths):
    app_db, ckpt_db = temp_db_paths
    db.init_db(app_db)
    ckpt_conn = sqlite3.connect(ckpt_db, check_same_thread=False)
    checkpointer = SqliteSaver(ckpt_conn)
    checkpointer.setup()

    try:
        # 1. Missing essentials -> needs_follow_up -> resume -> ready_for_review
        graph = build_contribution_graph(app_db, llm=FakeLLM("missing_once"), checkpointer=checkpointer)
        cfg = {"configurable": {"thread_id": "contrib:1:draftA"}}

        res1 = graph.invoke(
            {
                "user_id": 1,
                "draft_id": "draftA",
                "raw_answers": [{"question_id": "q1_company_role", "text": "TCS"}],
                "follow_up_answers": [],
                "follow_up_count": 0,
                "parallel_checks": [],
            },
            cfg,
        )
        assert res1["status"] == "needs_follow_up"
        assert 1 <= len(res1["follow_up_questions"]) <= 3

        res2 = graph.invoke({"follow_up_answers": ["SDE on-campus 2025-2026"], "parallel_checks": []}, cfg)
        assert res2["status"] == "ready_for_review"
        assert res2["quality"]["review_status"] == "ready"
        assert len(res2["parallel_checks"]) == 2

        # 2. Still missing after 1 follow-up -> incomplete_draft
        graph_inc = build_contribution_graph(app_db, llm=FakeLLM("always_missing"), checkpointer=checkpointer)
        cfg2 = {"configurable": {"thread_id": "contrib:1:draftB"}}
        graph_inc.invoke(
            {
                "user_id": 1,
                "draft_id": "draftB",
                "raw_answers": [{"question_id": "q1_company_role", "text": "TCS"}],
                "follow_up_answers": [],
                "follow_up_count": 0,
                "parallel_checks": [],
            },
            cfg2,
        )
        res_inc = graph_inc.invoke({"follow_up_answers": ["not sure"], "parallel_checks": []}, cfg2)
        assert res_inc["status"] == "incomplete_draft"
    finally:
        ckpt_conn.close()


def test_graph_b_validation_repair_and_fallback(temp_db_paths):
    app_db, _ = temp_db_paths
    db.init_db(app_db)
    with db.get_session(app_db) as session:
        user = db.create_user(session, "s@tmsl.edu", "Senior", auth.hash_password("pass123"), "senior", 2025)
        db.publish_experience_atomic(
            session,
            user.id,
            "seed-1",
            True,
            ExperienceDraft(
                company="TCS",
                role="SDE",
                hiring_type="on_campus",
                cycle="2025-2026",
                rounds=[RoundItem(round_order=1, round_type="Tech", topics=["SQL"], notes="Joins")],
                topics=["SQL"],
                public_summary="TCS SDE SQL round.",
                evidence_excerpts=[EvidenceExcerpt(question_id="q1_company_role", quote="TCS")],
            ),
        )
        company_id = db.list_companies(session)[0].id

    # Repair succeeds on 2nd attempt
    g_repair = build_preparation_graph(app_db, llm=FakeLLM("bad_plan_once"))
    res_rep = g_repair.invoke(
        {
            "user_id": 2,
            "company_id": company_id,
            "target_role": "SDE",
            "interview_date": "2026-02-01",
            "daily_hours": 2.0,
            "weak_topics": ["SQL"],
            "parallel_evidence": [],
            "repair_attempts": 0,
        }
    )
    assert res_rep["repair_attempts"] == 1
    assert res_rep["is_valid"] is True
    assert res_rep["plan"]["is_generic_fallback"] is False

    # Persistent invalid plan triggers generic fallback
    g_fallback = build_preparation_graph(app_db, llm=FakeLLM("always_bad_plan"))
    res_fb = g_fallback.invoke(
        {
            "user_id": 2,
            "company_id": company_id,
            "target_role": "SDE",
            "interview_date": "2026-02-01",
            "daily_hours": 2.0,
            "weak_topics": ["SQL"],
            "parallel_evidence": [],
            "repair_attempts": 0,
        }
    )
    assert res_fb["plan"]["is_generic_fallback"] is True
    assert len(res_fb["plan"]["tasks"]) >= 1
