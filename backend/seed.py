"""Idempotent seed script to populate data/app.db for testing junior & senior flows."""

import auth
import db
from config import get_settings
from schemas import EvidenceExcerpt, ExperienceDraft, PrepPlan, PrepTask, RoundItem

SEED_EXPERIENCES = [
    (
        "seed-tcs-1",
        ExperienceDraft(
            company="TCS",
            role="TCS Digital (SDE)",
            hiring_type="on_campus",
            cycle="2025-2026",
            rounds=[
                RoundItem(
                    round_order=1,
                    round_type="NQT Coding & Aptitude",
                    topics=["Arrays & Strings", "DSA"],
                    notes="2 coding problems (easy-medium string manipulation) + quantitative aptitude.",
                ),
                RoundItem(
                    round_order=2,
                    round_type="Technical + Managerial Interview",
                    topics=["SQL & Databases", "OOP & System Design", "Projects & Resume"],
                    notes="Asked about SQL joins, normalization, and final-year project architecture.",
                ),
            ],
            topics=["DSA", "Arrays & Strings", "SQL & Databases", "OOP & System Design", "Projects & Resume"],
            resources=["Striver A2Z DSA Sheet", "SQLBolt"],
            advice="Know every line of your resume project and practice SQL JOIN + GROUP BY queries.",
            public_summary="TCS Digital on-campus process with NQT coding followed by a combined technical and managerial round.",
            evidence_excerpts=[
                EvidenceExcerpt(question_id="q2_rounds", quote="2 coding problems + quantitative aptitude, then technical + managerial"),
                EvidenceExcerpt(question_id="q3_topics", quote="SQL joins, normalization, OOP, and project architecture"),
            ],
        ),
    ),
    (
        "seed-tcs-2",
        ExperienceDraft(
            company="TCS",
            role="TCS Prime",
            hiring_type="on_campus",
            cycle="2025-2026",
            rounds=[
                RoundItem(
                    round_order=1,
                    round_type="Advanced Coding",
                    topics=["Dynamic Programming", "Trees & Graphs"],
                    notes="1 DP on grids problem and 1 BFS shortest path question.",
                ),
                RoundItem(
                    round_order=2,
                    round_type="Technical Panel",
                    topics=["Operating Systems", "SQL & Databases", "DSA"],
                    notes="Deadlocks, indexing in B-trees, and live coding on linked list cycle detection.",
                ),
            ],
            topics=["Dynamic Programming", "Trees & Graphs", "Operating Systems", "SQL & Databases", "DSA"],
            resources=["NeetCode 150", "Gate Smashers OS Notes"],
            advice="Be ready to write clean code on paper/whiteboard and explain time complexity.",
            public_summary="TCS Prime on-campus hiring focused on medium-hard DSA, OS fundamentals, and database indexing.",
            evidence_excerpts=[
                EvidenceExcerpt(question_id="q3_topics", quote="DP on grids, BFS, deadlocks, and B-tree indexing"),
            ],
        ),
    ),
    (
        "seed-cognizant-1",
        ExperienceDraft(
            company="Cognizant",
            role="GenC Next",
            hiring_type="on_campus",
            cycle="2025-2026",
            rounds=[
                RoundItem(
                    round_order=1,
                    round_type="Skill-Based Assessment",
                    topics=["DSA", "SQL & Databases", "Web Development"],
                    notes="2 Java/Python coding questions, 2 SQL queries, and 1 HTML/CSS/JS debug.",
                ),
                RoundItem(
                    round_order=2,
                    round_type="Technical Interview",
                    topics=["SQL & Databases", "OOP & System Design"],
                    notes="Polymorphism, abstract classes vs interfaces, and writing an inner join query live.",
                ),
            ],
            topics=["DSA", "SQL & Databases", "Web Development", "OOP & System Design"],
            resources=["LeetCode Top SQL 50", "Refactoring Guru"],
            advice="Practice writing SQL queries without autocomplete; they test syntax directly.",
            public_summary="Cognizant GenC Next on-campus assessment and technical interview testing OOP, SQL, and web basics.",
            evidence_excerpts=[
                EvidenceExcerpt(question_id="q4_resources", quote="Practice writing SQL queries without autocomplete"),
            ],
        ),
    ),
    (
        "seed-infosys-1",
        ExperienceDraft(
            company="Infosys",
            role="Specialist Programmer",
            hiring_type="on_campus",
            cycle="2025-2026",
            rounds=[
                RoundItem(
                    round_order=1,
                    round_type="HackWithInfy Coding",
                    topics=["Dynamic Programming", "Trees & Graphs", "DSA"],
                    notes="3 competitive programming questions (greedy, DP, graph traversal).",
                ),
                RoundItem(
                    round_order=2,
                    round_type="Technical Interview",
                    topics=["DSA", "Operating Systems", "Computer Networks"],
                    notes="Asked about TCP vs UDP, process vs thread, and optimizing an O(n^2) solution.",
                ),
            ],
            topics=["Dynamic Programming", "Trees & Graphs", "DSA", "Operating Systems", "Computer Networks"],
            resources=["Striver A2Z DSA Sheet"],
            advice="Focus on greedy and DP patterns for the coding round; core CS subjects matter in the interview.",
            public_summary="Infosys Specialist Programmer selection via 3-problem coding test and core CS technical interview.",
            evidence_excerpts=[
                EvidenceExcerpt(question_id="q2_rounds", quote="3 competitive programming questions followed by core CS interview"),
            ],
        ),
    ),
    (
        "seed-persistent-1",
        ExperienceDraft(
            company="Persistent Systems",
            role="Software Engineer",
            hiring_type="on_campus",
            cycle="2025-2026",
            rounds=[
                RoundItem(
                    round_order=1,
                    round_type="Online Test",
                    topics=["DSA", "SQL & Databases", "Computer Networks"],
                    notes="MCQs on DBMS, CN, OS plus 2 coding questions.",
                ),
                RoundItem(
                    round_order=2,
                    round_type="Technical + HR",
                    topics=["Projects & Resume", "SQL & Databases", "HR & Behavioral"],
                    notes="Deep dive into REST APIs built in project, SQL window functions, and relocation willingness.",
                ),
            ],
            topics=["DSA", "SQL & Databases", "Computer Networks", "Projects & Resume", "HR & Behavioral"],
            resources=["SQLBolt", "STAR Method Templates"],
            advice="Be clear on how your backend project handles errors and database queries.",
            public_summary="Persistent Systems on-campus drive with CS fundamentals MCQ + coding and a project-heavy interview.",
            evidence_excerpts=[
                EvidenceExcerpt(question_id="q3_topics", quote="REST APIs in project, SQL window functions, and CS MCQs"),
            ],
        ),
    ),
]


def run_seed() -> None:
    settings = get_settings()
    db.init_db(settings.database_path)

    with db.get_session(settings.database_path) as session:
        senior = db.get_user_by_email(session, "senior@tmsl.edu")
        if not senior:
            senior = db.create_user(
                session,
                email="senior@tmsl.edu",
                name="Aarav Sen",
                password_hash=auth.hash_password("password123"),
                role="senior",
                batch_year=2025,
            )

        junior = db.get_user_by_email(session, "junior@tmsl.edu")
        if not junior:
            junior = db.create_user(
                session,
                email="junior@tmsl.edu",
                name="Riya Das",
                password_hash=auth.hash_password("password123"),
                role="junior",
                batch_year=2026,
            )

        tcs_exp_ids: list[int] = []
        for key, draft in SEED_EXPERIENCES:
            exp_id = db.publish_experience_atomic(
                session,
                user_id=senior.id,
                idempotency_key=key,
                consent_given=True,
                draft=draft,
            )
            if draft.company == "TCS":
                tcs_exp_ids.append(exp_id)

        companies = db.list_companies(session)
        tcs = next((c for c in companies if c.name == "TCS"), None)
        existing_plan = db.get_plan_by_id(session, 1, junior.id)
        if tcs and not existing_plan and tcs_exp_ids:
            db.save_plan_atomic(
                session,
                user_id=junior.id,
                company_id=tcs.id,
                target_role="TCS Digital (SDE)",
                interview_date="2026-02-15",
                plan=PrepPlan(
                    sample_size=len(tcs_exp_ids),
                    is_generic_fallback=False,
                    notes="Seeded sample plan prioritizing SQL and DSA from TCS reports.",
                    tasks=[
                        PrepTask(
                            day_index=1,
                            topic="SQL & Databases",
                            task_text="Practice INNER/LEFT JOINs, GROUP BY, and normalization examples.",
                            duration_mins=60,
                            cited_experience_ids=tcs_exp_ids,
                        ),
                        PrepTask(
                            day_index=1,
                            topic="Arrays & Strings",
                            task_text="Solve 3 medium string/array problems under 45 minutes.",
                            duration_mins=45,
                            cited_experience_ids=[tcs_exp_ids[0]],
                        ),
                        PrepTask(
                            day_index=2,
                            topic="Operating Systems",
                            task_text="Review deadlocks, scheduling, and B-tree indexing notes.",
                            duration_mins=60,
                            cited_experience_ids=[tcs_exp_ids[-1]],
                        ),
                    ],
                ),
            )

        print(f"Seeded {len(companies)} companies and {sum(c.report_count for c in companies)} published reports.")


if __name__ == "__main__":
    run_seed()
