"""SQLAlchemy 2.0 ORM models for PlacementDNA."""

from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('senior', 'junior')", name="ck_user_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    password_hash: Mapped[Optional[str]] = mapped_column(default=None)
    oauth_provider: Mapped[Optional[str]] = mapped_column(default=None)
    oauth_sub: Mapped[Optional[str]] = mapped_column(default=None)
    role: Mapped[str]
    can_contribute: Mapped[bool] = mapped_column(default=False)
    batch_year: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    normalized_name: Mapped[str] = mapped_column(unique=True)
    experiences: Mapped[list["Experience"]] = relationship(back_populates="company")


class Experience(Base):
    __tablename__ = "experiences"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'published', 'withdrawn')", name="ck_exp_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    role: Mapped[str]
    hiring_type: Mapped[str]
    cycle: Mapped[str]
    status: Mapped[str] = mapped_column(default="published")
    consent_given: Mapped[bool] = mapped_column(default=False)
    public_summary: Mapped[str] = mapped_column(Text)
    advice: Mapped[Optional[str]] = mapped_column(Text, default=None)
    topics_json: Mapped[str] = mapped_column(Text, default="[]")
    evidence_excerpts_json: Mapped[str] = mapped_column(Text, default="[]")
    idempotency_key: Mapped[Optional[str]] = mapped_column(unique=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    company: Mapped["Company"] = relationship(back_populates="experiences")
    rounds: Mapped[list["Round"]] = relationship(
        back_populates="experience", cascade="all, delete-orphan", order_by="Round.round_order"
    )


class Round(Base):
    __tablename__ = "rounds"

    id: Mapped[int] = mapped_column(primary_key=True)
    experience_id: Mapped[int] = mapped_column(ForeignKey("experiences.id", ondelete="CASCADE"))
    round_order: Mapped[int]
    round_type: Mapped[str]
    topics_json: Mapped[str] = mapped_column(Text, default="[]")
    notes: Mapped[str] = mapped_column(Text, default="")
    experience: Mapped["Experience"] = relationship(back_populates="rounds")


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    target_role: Mapped[str]
    interview_date: Mapped[str]
    sample_size: Mapped[int] = mapped_column(default=0)
    is_generic_fallback: Mapped[bool] = mapped_column(default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    needs_refresh: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    tasks: Mapped[list["PlanTask"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", order_by="PlanTask.day_index, PlanTask.id"
    )


class PlanTask(Base):
    __tablename__ = "plan_tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"))
    day_index: Mapped[int]
    topic: Mapped[str]
    task_text: Mapped[str] = mapped_column(Text)
    duration_mins: Mapped[int]
    cited_experience_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    completed: Mapped[bool] = mapped_column(default=False)
    plan: Mapped["Plan"] = relationship(back_populates="tasks")


class Flag(Base):
    __tablename__ = "flags"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    experience_id: Mapped[int] = mapped_column(ForeignKey("experiences.id", ondelete="CASCADE"))
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Bookmark(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "experience_id", name="uq_bookmark"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    experience_id: Mapped[int] = mapped_column(ForeignKey("experiences.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
