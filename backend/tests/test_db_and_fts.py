"""Tests for SQLite schema, FTS5 search, idempotency, and withdrawal side effects."""

import auth
import db
from schemas import EvidenceExcerpt, ExperienceDraft, PrepPlan, PrepTask, RoundItem


def _sample_draft() -> ExperienceDraft:
    return ExperienceDraft(
        company="Infosys",
        role="Systems Engineer",
        hiring_type="on_campus",
        cycle="2025-2026",
        rounds=[RoundItem(round_order=1, round_type="Technical", topics=["DSA", "SQL"], notes="Arrays + Joins")],
        topics=["DSA", "SQL"],
        resources=["SQLBolt"],
        advice="Revise SQL joins.",
        public_summary="Infosys on-campus Systems Engineer technical round.",
        evidence_excerpts=[EvidenceExcerpt(question_id="q1_company_role", quote="Infosys")],
    )


def test_publish_idempotency_and_company_intelligence(temp_db_paths):
    app_db, _ = temp_db_paths
    db.init_db(app_db)
    with db.get_session(app_db) as session:
        user = db.create_user(session, "s1@tmsl.edu", "Senior 1", auth.hash_password("pass123"), "senior", 2025)
        draft = _sample_draft()

        id1 = db.publish_experience_atomic(session, user.id, "idem-key-1", True, draft)
        id2 = db.publish_experience_atomic(session, user.id, "idem-key-1", True, draft)
        assert id1 == id2

        companies = db.list_companies(session)
        assert len(companies) == 1
        assert companies[0].name == "Infosys"
        assert companies[0].report_count == 1

        intel = db.get_company_intelligence(session, companies[0].id)
        assert intel is not None
        assert intel.sample_size == 1
        assert {tf.topic for tf in intel.topic_frequencies} == {"DSA", "SQL"}


def test_withdraw_removes_from_fts_and_flags_plans(temp_db_paths):
    app_db, _ = temp_db_paths
    db.init_db(app_db)
    with db.get_session(app_db) as session:
        senior = db.create_user(session, "s2@tmsl.edu", "Senior 2", auth.hash_password("pass123"), "senior", 2025)
        junior = db.create_user(session, "j1@tmsl.edu", "Junior 1", auth.hash_password("pass123"), "junior", 2026)

        exp_id = db.publish_experience_atomic(session, senior.id, "idem-key-2", True, _sample_draft())
        assert len(db.search_experiences_fts(session, "Infosys SQL")) == 1

        company_id = db.list_companies(session)[0].id
        plan = db.save_plan_atomic(
            session,
            junior.id,
            company_id,
            "Systems Engineer",
            "2026-01-20",
            PrepPlan(
                tasks=[PrepTask(day_index=1, topic="SQL", task_text="Study joins", duration_mins=60, cited_experience_ids=[exp_id])],
                sample_size=1,
            ),
        )
        assert plan.needs_refresh is False

        ok = db.withdraw_experience(session, exp_id, senior.id)
        assert ok is True
        assert db.search_experiences_fts(session, "Infosys SQL") == []

        refreshed_plan = db.get_plan_by_id(session, plan.id, junior.id)
        assert refreshed_plan is not None
        assert refreshed_plan.needs_refresh is True
