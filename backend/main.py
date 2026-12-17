"""FastAPI application entrypoint, lifespan management, and thin API routes."""

import sqlite3
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.responses import RedirectResponse
from langgraph.checkpoint.sqlite import SqliteSaver
from sqlalchemy.orm import Session

import auth
import db
import oauth
from config import get_settings
from graphs import build_contribution_graph, build_preparation_graph
from schemas import (
    CompanyIntelligence,
    CompanySummary,
    DraftRequest,
    DraftResponse,
    ExperienceDraft,
    ExperienceOut,
    ExperienceUpdateRequest,
    FlagRequest,
    PlanOut,
    PlanRequest,
    PrepPlan,
    PublishRequest,
    QualityReport,
    TaskProgressUpdate,
    TokenOut,
    UserCreate,
    UserLogin,
    UserOut,
)
from transcription import transcribe_audio_bytes


def create_app(
    llm: Optional[Any] = None,
    transcriber: Optional[Any] = None,
) -> FastAPI:
    """Create FastAPI app with injectable LLM/transcriber for clean testing."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings = get_settings()
        db.init_db(settings.database_path)
        Path(settings.checkpoint_path).parent.mkdir(parents=True, exist_ok=True)
        ckpt_conn = sqlite3.connect(settings.checkpoint_path, check_same_thread=False)
        checkpointer = SqliteSaver(ckpt_conn)
        checkpointer.setup()

        app.state.db_path = settings.database_path
        app.state.checkpointer = checkpointer
        app.state.contrib_graph = build_contribution_graph(
            settings.database_path, llm=llm, checkpointer=checkpointer
        )
        app.state.prep_graph = build_preparation_graph(settings.database_path, llm=llm)
        app.state.transcriber = transcriber
        try:
            yield
        finally:
            ckpt_conn.close()

    app = FastAPI(title="PlacementDNA API", version="0.1.0", lifespan=lifespan)

    def get_db():
        with db.get_session(app.state.db_path) as session:
            yield session

    # ------------------------------------------------------------------
    # Health & Auth
    # ------------------------------------------------------------------

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/auth/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
    def register(body: UserCreate, session: Session = Depends(get_db)):
        if db.get_user_by_email(session, body.email):
            raise HTTPException(status_code=400, detail="Email already registered")
        user = db.create_user(
            session,
            email=body.email,
            name=body.name,
            password_hash=auth.hash_password(body.password),
            role=body.role,
            batch_year=body.batch_year,
        )
        token = auth.create_access_token(user.id, user.role)
        return TokenOut(access_token=token, user=UserOut.model_validate(user))

    @app.post("/auth/login", response_model=TokenOut)
    def login(body: UserLogin, session: Session = Depends(get_db)):
        user = db.get_user_by_email(session, body.email)
        if not user or not user.password_hash or not auth.verify_password(body.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        token = auth.create_access_token(user.id, user.role)
        return TokenOut(access_token=token, user=UserOut.model_validate(user))

    @app.get("/auth/me", response_model=UserOut)
    def me(
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        user = session.get(db.User, current_user["id"])
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return UserOut.model_validate(user)

    @app.post("/auth/unlock-contributor", response_model=UserOut)
    def unlock_contributor_access(
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        user = db.unlock_contributor(session, current_user["id"])
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return UserOut.model_validate(user)

    @app.get("/auth/oauth/{provider}/start")
    def oauth_start(provider: str):
        url = oauth.get_authorize_url(provider)
        return RedirectResponse(url=url)

    @app.get("/auth/oauth/{provider}/callback")
    def oauth_callback(provider: str, code: str, session: Session = Depends(get_db)):
        info = oauth.exchange_oauth_code(provider, code)
        user = db.get_or_create_oauth_user(
            session,
            email=info["email"],
            name=info["name"],
            provider=provider,
            sub=info["sub"],
        )
        token = auth.create_access_token(user.id, user.role)
        settings = get_settings()
        return RedirectResponse(url=f"{settings.frontend_url}/auth?token={token}")

    # ------------------------------------------------------------------
    # Voice Transcription
    # ------------------------------------------------------------------

    def require_contributor(current_user: dict, session: Session) -> None:
        user = session.get(db.User, current_user["id"])
        if not user or not user.can_contribute:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Contributor access required. Unlock it after attending an interview.",
            )

    @app.post("/experiences/transcribe")
    async def transcribe_experience_audio(
        consent_given: bool = Form(...),
        audio: UploadFile = File(...),
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        require_contributor(current_user, session)
        if not consent_given:
            raise HTTPException(status_code=400, detail="Voice transcription requires consent")
        settings = get_settings()
        raw = await audio.read()
        if not raw:
            raise HTTPException(status_code=400, detail="Empty audio file")
        if len(raw) > settings.max_upload_bytes:
            raise HTTPException(status_code=413, detail="Audio file exceeds 10 MB limit")

        text = transcribe_audio_bytes(
            raw,
            filename=audio.filename or "recording.webm",
            transcriber=app.state.transcriber,
        )
        return {"transcript": text}

    # ------------------------------------------------------------------
    # Graph A: Experience Drafts & Publishing
    # ------------------------------------------------------------------

    @app.post("/experiences/draft", response_model=DraftResponse)
    def create_or_resume_draft(
        body: DraftRequest,
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        require_contributor(current_user, session)
        if not body.consent_given:
            raise HTTPException(status_code=400, detail="Consent is required")

        draft_id = body.draft_id or uuid.uuid4().hex[:12]
        thread_id = f"contrib:{current_user['id']}:{draft_id}"
        config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 15}

        graph = app.state.contrib_graph
        existing_state = graph.get_state(config)

        if existing_state and existing_state.values and body.follow_up_answers:
            # Resume existing draft thread with senior's follow-up answers
            prev_follow_ups = list(existing_state.values.get("follow_up_answers", []))
            inputs: dict[str, Any] = {
                "follow_up_answers": prev_follow_ups + body.follow_up_answers,
                "parallel_checks": [],
            }
            if body.answers:
                inputs["raw_answers"] = [a.model_dump() for a in body.answers]
        else:
            if not body.answers:
                raise HTTPException(status_code=400, detail="Answers are required")
            inputs = {
                "user_id": current_user["id"],
                "draft_id": draft_id,
                "raw_answers": [a.model_dump() for a in body.answers],
                "follow_up_answers": body.follow_up_answers,
                "follow_up_count": 0,
                "parallel_checks": [],
            }

        result = graph.invoke(inputs, config)
        quality = None
        if result.get("quality"):
            quality = QualityReport(**result["quality"])

        return DraftResponse(
            draft_id=draft_id,
            thread_id=thread_id,
            status=result["status"],
            follow_up_questions=result.get("follow_up_questions", []),
            draft=ExperienceDraft(**result["draft"]),
            quality=quality,
        )

    @app.post("/experiences/publish", response_model=ExperienceOut, status_code=status.HTTP_201_CREATED)
    def publish_experience(
        body: PublishRequest,
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        require_contributor(current_user, session)
        if not body.consent_given:
            raise HTTPException(status_code=400, detail="Publishing requires consent")
        exp_id = db.publish_experience_atomic(
            session,
            user_id=current_user["id"],
            idempotency_key=body.idempotency_key,
            consent_given=body.consent_given,
            draft=body.draft,
        )
        exp = db.get_experience_by_id(session, exp_id)
        if not exp:
            raise HTTPException(status_code=500, detail="Failed to load published experience")
        return exp

    @app.get("/experiences/mine", response_model=list[ExperienceOut])
    def list_my_experiences(
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        return db.list_user_experiences(session, current_user["id"])

    @app.patch("/experiences/{exp_id}", response_model=ExperienceOut)
    def edit_experience(
        exp_id: int,
        body: ExperienceUpdateRequest,
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        updated = db.update_experience(
            session, exp_id, current_user["id"], body.public_summary, body.advice
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Experience not found or forbidden")
        return updated

    @app.delete("/experiences/{exp_id}")
    def withdraw_experience(
        exp_id: int,
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        ok = db.withdraw_experience(session, exp_id, current_user["id"])
        if not ok:
            raise HTTPException(status_code=404, detail="Experience not found or forbidden")
        return {"status": "withdrawn", "id": exp_id}

    @app.post("/experiences/{exp_id}/flag", status_code=status.HTTP_201_CREATED)
    def flag_experience(
        exp_id: int,
        body: FlagRequest,
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        if not db.get_experience_by_id(session, exp_id):
            raise HTTPException(status_code=404, detail="Experience not found")
        flag_id = db.create_flag(session, current_user["id"], exp_id, body.reason)
        return {"flag_id": flag_id, "status": "flagged"}

    # ------------------------------------------------------------------
    # Explore & Company Intelligence (Deterministic ORM)
    # ------------------------------------------------------------------

    @app.get("/companies", response_model=list[CompanySummary])
    def list_companies(session: Session = Depends(get_db)):
        return db.list_companies(session)

    @app.get("/companies/{company_id}/intelligence", response_model=CompanyIntelligence)
    def company_intelligence(
        company_id: int,
        role: Optional[str] = None,
        cycle: Optional[str] = None,
        session: Session = Depends(get_db),
    ):
        intel = db.get_company_intelligence(session, company_id, role=role, cycle=cycle)
        if not intel:
            raise HTTPException(status_code=404, detail="Company not found")
        return intel

    # ------------------------------------------------------------------
    # Graph B: Preparation Plans & Progress
    # ------------------------------------------------------------------

    @app.post("/plans", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
    def create_plan(
        body: PlanRequest,
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        result = app.state.prep_graph.invoke(
            {
                "user_id": current_user["id"],
                "company_id": body.company_id,
                "target_role": body.target_role,
                "interview_date": body.interview_date,
                "daily_hours": body.daily_hours,
                "weak_topics": body.weak_topics,
                "parallel_evidence": [],
                "repair_attempts": 0,
            },
            {"recursion_limit": 15},
        )
        plan = PrepPlan(**result["plan"])
        return db.save_plan_atomic(
            session,
            user_id=current_user["id"],
            company_id=body.company_id,
            target_role=body.target_role,
            interview_date=body.interview_date,
            plan=plan,
        )

    @app.get("/plans/{plan_id}", response_model=PlanOut)
    def get_plan(
        plan_id: int,
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        plan = db.get_plan_by_id(session, plan_id, current_user["id"])
        if not plan:
            raise HTTPException(status_code=404, detail="Plan not found")
        return plan

    @app.patch("/plans/{plan_id}/tasks/{task_id}", response_model=PlanOut)
    def toggle_task(
        plan_id: int,
        task_id: int,
        body: TaskProgressUpdate,
        current_user: dict = Depends(auth.get_current_user),
        session: Session = Depends(get_db),
    ):
        plan = db.update_task_progress(
            session, plan_id, task_id, current_user["id"], body.completed
        )
        if not plan:
            raise HTTPException(status_code=404, detail="Plan or task not found")
        return plan

    return app


app = create_app()
