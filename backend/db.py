"""SQLAlchemy 2.0 ORM repository layer + SQLite FTS5 keyword search."""

import json
import re
from collections import Counter
from pathlib import Path
from typing import Optional

from sqlalchemy import Engine, create_engine, event, func, select, text, update
from sqlalchemy.orm import Session, joinedload

from models import Base, Company, Experience, Flag, Plan, PlanTask, Round, User
from schemas import (
    CompanyIntelligence,
    CompanySummary,
    EvidenceExcerpt,
    ExperienceDraft,
    ExperienceOut,
    PlanOut,
    PrepPlan,
    PrepTask,
    RoundItem,
    TopicFrequency,
)

_ENGINES: dict[str, Engine] = {}


def get_engine(db_path: str) -> Engine:
    if db_path in _ENGINES:
        return _ENGINES[db_path]

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_conn, _record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

    _ENGINES[db_path] = engine
    return engine


def get_session(db_path: str) -> Session:
    return Session(get_engine(db_path))


def init_db(db_path: str) -> None:
    engine = get_engine(db_path)
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(users);")).all()}
        if "oauth_provider" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN oauth_provider TEXT;"))
        if "oauth_sub" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN oauth_sub TEXT;"))
        if "can_contribute" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN can_contribute BOOLEAN DEFAULT 0;"))
            conn.execute(text("UPDATE users SET can_contribute = 1 WHERE role = 'senior';"))

        conn.execute(
            text(
                "CREATE VIRTUAL TABLE IF NOT EXISTS experiences_fts "
                "USING fts5(experience_id UNINDEXED, company, role, topics, public_summary);"
            )
        )


def normalize_company_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


# --- Users ---

def create_user(
    session: Session, email: str, name: str, password_hash: str, role: str, batch_year: int
) -> User:
    user = User(
        email=email.strip().lower(),
        name=name.strip(),
        password_hash=password_hash,
        role=role,
        can_contribute=(role == "senior"),
        batch_year=batch_year,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def unlock_contributor(session: Session, user_id: int) -> Optional[User]:
    user = session.get(User, user_id)
    if not user:
        return None
    user.can_contribute = True
    session.commit()
    session.refresh(user)
    return user


def get_user_by_email(session: Session, email: str) -> Optional[User]:
    return session.scalar(select(User).where(User.email == email.strip().lower()))


def get_or_create_oauth_user(
    session: Session, email: str, name: str, provider: str, sub: str
) -> User:
    user = get_user_by_email(session, email)
    if user:
        if not user.oauth_provider:
            user.oauth_provider = provider
            user.oauth_sub = sub
            session.commit()
            session.refresh(user)
        return user

    user = User(
        email=email.strip().lower(),
        name=name.strip() or email.split("@")[0],
        password_hash=None,
        oauth_provider=provider,
        oauth_sub=sub,
        role="junior",
        batch_year=2026,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


# --- Companies & Experiences ---

def get_or_create_company(session: Session, name: str) -> Company:
    norm = normalize_company_name(name)
    company = session.scalar(select(Company).where(Company.normalized_name == norm))
    if company:
        return company
    company = Company(name=name.strip(), normalized_name=norm)
    session.add(company)
    session.flush()
    return company


def get_company_by_name(session: Session, name: str) -> Optional[Company]:
    return session.scalar(
        select(Company).where(Company.normalized_name == normalize_company_name(name))
    )


def publish_experience_atomic(
    session: Session,
    user_id: int,
    idempotency_key: str,
    consent_given: bool,
    draft: ExperienceDraft,
) -> int:
    existing = session.scalar(
        select(Experience).where(Experience.idempotency_key == idempotency_key)
    )
    if existing:
        return existing.id

    company_name = draft.company or "Unknown Company"
    company = get_or_create_company(session, company_name)

    exp = Experience(
        user_id=user_id,
        company_id=company.id,
        role=draft.role or "Unknown Role",
        hiring_type=draft.hiring_type or "unknown",
        cycle=draft.cycle or "Unknown Cycle",
        status="published",
        consent_given=consent_given,
        public_summary=draft.public_summary,
        advice=draft.advice,
        topics_json=json.dumps(draft.topics),
        evidence_excerpts_json=json.dumps([e.model_dump() for e in draft.evidence_excerpts]),
        idempotency_key=idempotency_key,
        rounds=[
            Round(
                round_order=r.round_order,
                round_type=r.round_type,
                topics_json=json.dumps(r.topics),
                notes=r.notes,
            )
            for r in draft.rounds
        ],
    )
    session.add(exp)
    session.flush()

    session.execute(
        text(
            "INSERT INTO experiences_fts (experience_id, company, role, topics, public_summary) "
            "VALUES (:exp_id, :company, :role, :topics, :summary)"
        ),
        {
            "exp_id": exp.id,
            "company": company_name,
            "role": exp.role,
            "topics": " ".join(draft.topics),
            "summary": draft.public_summary,
        },
    )
    session.commit()
    return exp.id


def _to_experience_out(exp: Experience) -> ExperienceOut:
    rounds = [
        RoundItem(
            round_order=r.round_order,
            round_type=r.round_type,
            topics=json.loads(r.topics_json),
            notes=r.notes,
        )
        for r in exp.rounds
    ]
    excerpts = [EvidenceExcerpt(**e) for e in json.loads(exp.evidence_excerpts_json)]
    return ExperienceOut(
        id=exp.id,
        company=exp.company.name,
        role=exp.role,
        hiring_type=exp.hiring_type,
        cycle=exp.cycle,
        status=exp.status,
        public_summary=exp.public_summary,
        advice=exp.advice,
        rounds=rounds,
        evidence_excerpts=excerpts,
    )


def get_experience_by_id(session: Session, exp_id: int) -> Optional[ExperienceOut]:
    exp = session.scalar(
        select(Experience)
        .options(joinedload(Experience.company), joinedload(Experience.rounds))
        .where(Experience.id == exp_id)
    )
    if not exp:
        return None
    return _to_experience_out(exp)


def list_user_experiences(session: Session, user_id: int) -> list[ExperienceOut]:
    exps = (
        session.scalars(
            select(Experience)
            .options(joinedload(Experience.company), joinedload(Experience.rounds))
            .where(Experience.user_id == user_id)
            .order_by(Experience.created_at.desc())
        )
        .unique()
        .all()
    )
    return [_to_experience_out(e) for e in exps]


def update_experience(
    session: Session, exp_id: int, user_id: int, public_summary: Optional[str], advice: Optional[str]
) -> Optional[ExperienceOut]:
    exp = session.get(Experience, exp_id)
    if not exp or exp.user_id != user_id:
        return None

    if public_summary is not None:
        exp.public_summary = public_summary
        session.execute(
            text("UPDATE experiences_fts SET public_summary = :s WHERE experience_id = :id"),
            {"s": public_summary, "id": exp_id},
        )
    if advice is not None:
        exp.advice = advice

    session.commit()
    return get_experience_by_id(session, exp_id)


def withdraw_experience(session: Session, exp_id: int, user_id: int) -> bool:
    exp = session.get(Experience, exp_id)
    if not exp or exp.user_id != user_id:
        return False

    exp.status = "withdrawn"
    session.execute(text("DELETE FROM experiences_fts WHERE experience_id = :id"), {"id": exp_id})
    session.execute(update(Plan).where(Plan.company_id == exp.company_id).values(needs_refresh=True))
    session.commit()
    return True


def list_companies(session: Session) -> list[CompanySummary]:
    rows = session.execute(
        select(Company.id, Company.name, func.count(Experience.id).label("report_count"))
        .join(Experience, (Experience.company_id == Company.id) & (Experience.status == "published"))
        .group_by(Company.id, Company.name)
        .order_by(func.count(Experience.id).desc(), Company.name.asc())
    ).all()
    return [CompanySummary(id=r.id, name=r.name, report_count=r.report_count) for r in rows]


def get_company_intelligence(
    session: Session, company_id: int, role: Optional[str] = None, cycle: Optional[str] = None
) -> Optional[CompanyIntelligence]:
    company = session.get(Company, company_id)
    if not company:
        return None

    stmt = (
        select(Experience)
        .options(joinedload(Experience.company), joinedload(Experience.rounds))
        .where(Experience.company_id == company_id, Experience.status == "published")
        .order_by(Experience.created_at.desc())
    )
    if role:
        stmt = stmt.where(func.lower(Experience.role) == role.strip().lower())
    if cycle:
        stmt = stmt.where(func.lower(Experience.cycle) == cycle.strip().lower())

    exps = session.scalars(stmt).unique().all()
    topic_counts: Counter[str] = Counter()
    for exp in exps:
        for topic in json.loads(exp.topics_json):
            topic_counts[topic] += 1

    return CompanyIntelligence(
        company_id=company.id,
        company_name=company.name,
        sample_size=len(exps),
        roles=sorted({e.role for e in exps}),
        cycles=sorted({e.cycle for e in exps}),
        topic_frequencies=[TopicFrequency(topic=t, count=c) for t, c in topic_counts.most_common()],
        experiences=[_to_experience_out(e) for e in exps],
    )


def get_company_cycles(session: Session, company_name: str) -> list[str]:
    rows = session.scalars(
        select(Experience.cycle)
        .join(Company, Company.id == Experience.company_id)
        .where(
            Company.normalized_name == normalize_company_name(company_name),
            Experience.status == "published",
        )
        .distinct()
    ).all()
    return list(rows)


def create_flag(session: Session, user_id: int, exp_id: int, reason: str) -> int:
    flag = Flag(user_id=user_id, experience_id=exp_id, reason=reason)
    session.add(flag)
    session.commit()
    return flag.id


# --- SQLite FTS5 Search ---

def search_experiences_fts(
    session: Session, query: str, company_name: Optional[str] = None, limit: int = 5
) -> list[dict]:
    tokens = re.findall(r"[A-Za-z0-9_]+", query)
    if not tokens:
        return []
    fts_query = " OR ".join(tokens[:12])

    sql = (
        "SELECT e.id, c.name AS company, e.role, e.hiring_type, e.cycle, "
        "e.public_summary, e.topics_json "
        "FROM experiences_fts f "
        "JOIN experiences e ON e.id = f.experience_id "
        "JOIN companies c ON c.id = e.company_id "
        "WHERE experiences_fts MATCH :fts_query AND e.status = 'published' "
    )
    params: dict = {"fts_query": fts_query, "limit": limit}
    if company_name:
        sql += "AND c.normalized_name = :norm_company "
        params["norm_company"] = normalize_company_name(company_name)
    sql += "ORDER BY bm25(experiences_fts) LIMIT :limit"

    rows = session.execute(text(sql), params).mappings().all()
    return [dict(r) for r in rows]


# --- Plans & Progress ---

def _to_plan_out(plan: Plan) -> PlanOut:
    tasks = [
        PrepTask(
            id=t.id,
            day_index=t.day_index,
            topic=t.topic,
            task_text=t.task_text,
            duration_mins=t.duration_mins,
            cited_experience_ids=json.loads(t.cited_experience_ids_json),
            completed=t.completed,
        )
        for t in plan.tasks
    ]
    return PlanOut(
        id=plan.id,
        company_id=plan.company_id,
        target_role=plan.target_role,
        interview_date=plan.interview_date,
        needs_refresh=plan.needs_refresh,
        sample_size=plan.sample_size,
        is_generic_fallback=plan.is_generic_fallback,
        notes=plan.notes,
        tasks=tasks,
    )


def save_plan_atomic(
    session: Session, user_id: int, company_id: int, target_role: str, interview_date: str, plan: PrepPlan
) -> PlanOut:
    orm_plan = Plan(
        user_id=user_id,
        company_id=company_id,
        target_role=target_role,
        interview_date=interview_date,
        sample_size=plan.sample_size,
        is_generic_fallback=plan.is_generic_fallback,
        notes=plan.notes,
        tasks=[
            PlanTask(
                day_index=t.day_index,
                topic=t.topic,
                task_text=t.task_text,
                duration_mins=t.duration_mins,
                cited_experience_ids_json=json.dumps(t.cited_experience_ids),
                completed=t.completed,
            )
            for t in plan.tasks
        ],
    )
    session.add(orm_plan)
    session.commit()
    return get_plan_by_id(session, orm_plan.id, user_id)


def get_plan_by_id(session: Session, plan_id: int, user_id: int) -> Optional[PlanOut]:
    orm_plan = session.scalar(
        select(Plan).options(joinedload(Plan.tasks)).where(Plan.id == plan_id, Plan.user_id == user_id)
    )
    if not orm_plan:
        return None
    return _to_plan_out(orm_plan)


def update_task_progress(
    session: Session, plan_id: int, task_id: int, user_id: int, completed: bool
) -> Optional[PlanOut]:
    orm_plan = session.scalar(select(Plan).where(Plan.id == plan_id, Plan.user_id == user_id))
    if not orm_plan:
        return None
    task = session.scalar(
        select(PlanTask).where(PlanTask.id == task_id, PlanTask.plan_id == plan_id)
    )
    if not task:
        return None
    task.completed = completed
    session.commit()
    return get_plan_by_id(session, plan_id, user_id)
