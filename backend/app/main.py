import os
import re
import traceback
from typing import Any
from uuid import uuid4
from datetime import datetime, timezone
import json
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, Header, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=True)

from .db import get_db
from .auth import (
    create_candidate_token,
    verify_candidate_token,
    create_recruiter_token,
    verify_recruiter_token,
)
from .storage import presign_put, upload_bytes
from .llm import (
    generate_candidate_questions,
    score_interview_answers,
    evaluate_question_models,
    evaluate_scoring_models,
)
from .email_notify import send_interview_invite_email
from .resume_parser import (
    extract_email_from_text,
    extract_resume_text,
    parse_resume_to_markdown,
)
from .transcription import transcribe_media_bytes
from .security import hash_password, verify_password

app = FastAPI(title="FYP Module 0", debug=True)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:5174",
        "http://localhost:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def _log_requests(request, call_next):
    # Helpful for debugging CORS/network issues in dev.
    origin = request.headers.get("origin")
    log_path = Path(__file__).resolve().parents[1] / "dev.log"
    try:
        with log_path.open("a", encoding="utf-8") as f:
            f.write(f"REQ {request.method} {request.url.path} origin={origin}\n")
    except Exception:
        pass
    try:
        return await call_next(request)
    except Exception as exc:
        tb = traceback.format_exc()
        try:
            with log_path.open("a", encoding="utf-8") as f:
                f.write(f"ERR {request.method} {request.url.path}: {exc}\n{tb}\n")
        except Exception:
            pass
        # Return a response so CORS middleware can still add headers.
        return JSONResponse(status_code=500, content={"detail": "Internal Server Error", "error": str(exc)})


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request, exc: Exception):
    # In dev we prefer to return JSON so the frontend can display it.
    tb = traceback.format_exc()
    print(f"UNHANDLED {request.method} {request.url.path}: {exc}\n{tb}")
    return JSONResponse(status_code=500, content={"detail": "Internal Server Error", "error": str(exc)})

PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000")
# Where candidates open invite links (React app), not the API root.
CANDIDATE_APP_BASE_URL = "http://127.0.0.1:5173"
MAX_INTERVIEW_ATTEMPTS = 3

S3_BUCKET_CVS = os.getenv("S3_BUCKET_CVS", "cvs")
S3_BUCKET_RESPONSES = os.getenv("S3_BUCKET_RESPONSES", "responses")
S3_BUCKET_TTS = os.getenv("S3_BUCKET_TTS", "tts")

ALLOWED_QTYPES = {"behavioral", "technical", "screening", "custom"}


def _candidate_invite_url(token: str) -> str:
    return f"{CANDIDATE_APP_BASE_URL.rstrip('/')}/interview/{token}"


def _maybe_send_invite_email(
    *,
    to_email: str | None,
    full_name: str,
    invite_url: str,
    job_title: str | None,
) -> tuple[bool, str]:
    if not to_email or not str(to_email).strip():
        return False, "no candidate email — add email on the candidate or extract it from CV on import"
    return send_interview_invite_email(
        to_email=str(to_email).strip(),
        candidate_name=full_name or "Candidate",
        invite_url=invite_url,
        job_title=job_title,
    )


class RegisterRequest(BaseModel):
    full_name: str
    email: EmailStr
    company: str | None = None
    password: str = Field(min_length=6)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    token: str
    user: dict


class JobCreate(BaseModel):
    title: str
    description: str | None = None


class QuestionCreate(BaseModel):
    order_index: int
    prompt: str
    qtype: str = Field(default="custom", alias="type")
    time_limit_sec: int | None = None

    class Config:
        populate_by_name = True


class CandidateInvite(BaseModel):
    full_name: str
    email: EmailStr | None = None
    link_expires_minutes: int = 48 * 60


class GenerateCandidateQuestionsRequest(BaseModel):
    resume_text: str
    question_count: int = Field(default=5, ge=3, le=12)


class CandidateCreateRequest(BaseModel):
    full_name: str
    email: EmailStr | None = None


class PresignUpload(BaseModel):
    kind: str  # "cv" | "response" | "tts"
    content_type: str
    job_id: str
    candidate_id: str
    filename: str

class AnswerStartRequest(BaseModel):
    token: str
    question_id: str
    filename: str = "answer.webm"
    content_type: str = "audio/webm"


class AnswerStartResponse(BaseModel):
    answer_id: str
    upload_url: str
    s3_bucket: str
    s3_key: str


class AnswerSubmitRequest(BaseModel):
    token: str
    question_id: str
    response_text: str | None = None
    response_audio_s3_key: str | None = None


class CheatLogRequest(BaseModel):
    token: str
    event_type: str
    meta: dict | None = None


class StartInterviewRequest(BaseModel):
    token: str


def _ensure_users_table(db: Session) -> None:
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS users (
          user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          full_name TEXT NOT NULL,
          email TEXT NOT NULL UNIQUE,
          company TEXT,
          password_hash TEXT NOT NULL,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
    """))
    db.execute(text("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);"))
    db.commit()


def _ensure_interview_columns(db: Session) -> None:
    """Interview attempts, video keys, transcripts (response_text), per-answer and overall scores."""
    db.execute(text("ALTER TABLE candidates ADD COLUMN IF NOT EXISTS interview_attempts INT NOT NULL DEFAULT 0;"))
    db.execute(text("ALTER TABLE candidates ADD COLUMN IF NOT EXISTS interview_score_json JSONB;"))
    # Keep as TEXT because candidates.link_jti is TEXT (uuid string).
    db.execute(text("ALTER TABLE candidates ADD COLUMN IF NOT EXISTS interview_started_jti TEXT;"))
    db.execute(text("ALTER TABLE candidates ADD COLUMN IF NOT EXISTS interview_started_at TIMESTAMPTZ;"))
    db.execute(text("ALTER TABLE answers ADD COLUMN IF NOT EXISTS response_video_s3_key TEXT;"))
    db.execute(text("ALTER TABLE answers ADD COLUMN IF NOT EXISTS score_json JSONB;"))
    # Some databases ship with answers.question_id FK -> questions(question_id).
    # We also store candidate_questions IDs in answers.question_id, so that FK breaks uploads.
    # Drop it if present to allow either questions or candidate_questions IDs.
    try:
        db.execute(text("ALTER TABLE answers DROP CONSTRAINT IF EXISTS answers_question_id_fkey;"))
    except Exception:
        db.rollback()
    db.commit()


def _ensure_jobs_ownership(db: Session, user_id: str | None = None) -> None:
    """
    Multi-tenant ownership: each job belongs to a recruiter user.
    Existing databases are migrated in-place.
    """
    _ensure_users_table(db)
    db.execute(text("""
        ALTER TABLE jobs
        ADD COLUMN IF NOT EXISTS created_by_user_id UUID;
    """))
    # Optional FK (only if missing). If it fails (e.g. permissions), we still keep the column.
    try:
        db.execute(text("""
            DO $$
            BEGIN
              IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'fk_jobs_created_by_user'
              ) THEN
                ALTER TABLE jobs
                ADD CONSTRAINT fk_jobs_created_by_user
                FOREIGN KEY (created_by_user_id) REFERENCES users(user_id) ON DELETE SET NULL;
              END IF;
            END $$;
        """))
    except Exception:
        db.rollback()
    db.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_jobs_created_by_user_id ON jobs(created_by_user_id);
    """))
    db.commit()

    # Legacy databases may have jobs created before ownership existed.
    # If there is only one recruiter account, claim those orphaned rows so
    # existing jobs remain visible after the ownership filter is introduced.
    if not user_id:
        return

    user_count = int(db.execute(text("SELECT COUNT(*) FROM users")).scalar_one() or 0)
    if user_count != 1:
        return

    legacy_jobs = int(
        db.execute(text("SELECT COUNT(*) FROM jobs WHERE created_by_user_id IS NULL")).scalar_one() or 0
    )
    if legacy_jobs == 0:
        return

    db.execute(
        text("""
            UPDATE jobs
            SET created_by_user_id = :uid
            WHERE created_by_user_id IS NULL
        """),
        {"uid": user_id},
    )
    db.commit()


def recruiter_user(
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    _ensure_users_table(db)
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authorization must be Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = verify_recruiter_token(token)
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")
    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token subject")

    u = db.execute(
        text("SELECT user_id, full_name, email, company FROM users WHERE user_id=:uid"),
        {"uid": user_id},
    ).mappings().first()
    if not u:
        raise HTTPException(status_code=401, detail="User not found")
    _ensure_jobs_ownership(db, str(u["user_id"]))
    return u


def _require_owned_job(db: Session, job_id: str, user_id: str) -> dict:
    _ensure_jobs_ownership(db, user_id)
    job = db.execute(
        text("""
            SELECT job_id, title, description, created_at, created_by_user_id
            FROM jobs
            WHERE job_id=:job_id AND created_by_user_id=:uid
        """),
        {"job_id": job_id, "uid": user_id},
    ).mappings().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.post("/auth/register", response_model=AuthResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    _ensure_users_table(db)
    existing = db.execute(
        text("SELECT 1 FROM users WHERE lower(email)=lower(:email)"),
        {"email": str(payload.email)},
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    password_hash = hash_password(payload.password)
    user_id = db.execute(
        text("""
            INSERT INTO users (full_name, email, company, password_hash)
            VALUES (:full_name, :email, :company, :password_hash)
            RETURNING user_id
        """),
        {
            "full_name": payload.full_name,
            "email": str(payload.email),
            "company": payload.company,
            "password_hash": password_hash,
        },
    ).scalar_one()
    db.commit()
    token = create_recruiter_token(str(user_id))
    return {
        "token": token,
        "user": {
            "user_id": str(user_id),
            "full_name": payload.full_name,
            "email": str(payload.email),
            "company": payload.company,
        },
    }


@app.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    _ensure_users_table(db)
    u = db.execute(
        text("SELECT user_id, full_name, email, company, password_hash FROM users WHERE lower(email)=lower(:email)"),
        {"email": str(payload.email)},
    ).mappings().first()
    if not u or not verify_password(payload.password, u["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_recruiter_token(str(u["user_id"]))
    return {
        "token": token,
        "user": {
            "user_id": str(u["user_id"]),
            "full_name": u["full_name"],
            "email": u["email"],
            "company": u["company"],
        },
    }


def _ensure_candidate_questions_table(db: Session) -> None:
    # Ensure enum exists (needed for CAST(... AS question_type)).
    db.execute(text("""
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'question_type') THEN
            CREATE TYPE question_type AS ENUM ('behavioral', 'technical', 'screening', 'custom');
          END IF;
        END $$;
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS candidate_questions (
          candidate_question_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          candidate_id UUID NOT NULL REFERENCES candidates(candidate_id) ON DELETE CASCADE,
          attempt_no INT NOT NULL DEFAULT 1,
          question_id UUID REFERENCES questions(question_id) ON DELETE SET NULL,
          order_index INT NOT NULL,
          prompt TEXT NOT NULL,
          type question_type NOT NULL DEFAULT 'custom',
          time_limit_sec INT,
          source TEXT NOT NULL DEFAULT 'llm',
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          UNIQUE(candidate_id, order_index)
        );
    """))
    # Migration: allow multiple attempts (fresh questions each attempt).
    db.execute(text("ALTER TABLE candidate_questions ADD COLUMN IF NOT EXISTS attempt_no INT NOT NULL DEFAULT 1;"))
    db.execute(text("ALTER TABLE candidate_questions DROP CONSTRAINT IF EXISTS candidate_questions_candidate_id_order_index_key;"))
    db.execute(text("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_candidate_questions_candidate_attempt_order
        ON candidate_questions(candidate_id, attempt_no, order_index);
    """))
    db.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_candidate_questions_candidate
        ON candidate_questions(candidate_id);
    """))
    db.execute(text("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_candidate_questions_candidate_question_id
        ON candidate_questions(candidate_id, question_id)
        WHERE question_id IS NOT NULL;
    """))
    db.commit()


def _ensure_candidate_resume_columns(db: Session) -> None:
    """
    Store extracted resume text and original CV location so we can generate questions on link open
    (rather than during CV upload).
    """
    db.execute(text("ALTER TABLE candidates ADD COLUMN IF NOT EXISTS resume_text TEXT;"))
    db.execute(text("ALTER TABLE candidates ADD COLUMN IF NOT EXISTS cv_s3_key TEXT;"))
    db.commit()


def _maybe_generate_questions_on_open(
    *,
    db: Session,
    candidate_id: str,
    job_id: str,
    question_count: int = 5,
) -> None:
    """
    If the candidate has resume_text and no personalized questions yet, generate and persist them.
    Uses a row lock to avoid double-generation on concurrent opens.
    """
    _ensure_candidate_questions_table(db)
    _ensure_candidate_resume_columns(db)

    # Lock candidate row so only one request generates questions.
    c = db.execute(
        text("""
            SELECT candidate_id, resume_text
            FROM candidates
            WHERE candidate_id = :cid AND job_id = :jid
            FOR UPDATE
        """),
        {"cid": candidate_id, "jid": job_id},
    ).mappings().first()
    if not c:
        return

    existing = db.execute(
        text("SELECT 1 FROM candidate_questions WHERE candidate_id=:cid LIMIT 1"),
        {"cid": candidate_id},
    ).first()
    if existing:
        return

    resume_text = (c.get("resume_text") or "").strip()
    if not resume_text:
        return

    job_row = db.execute(
        text("SELECT description FROM jobs WHERE job_id = :jid"),
        {"jid": job_id},
    ).mappings().first()
    job_description = (job_row or {}).get("description") or ""

    generated = generate_candidate_questions(
        job_description=job_description,
        resume_text=resume_text[:12000],
        question_count=question_count,
    )
    if not generated:
        # Don't fail link open; just fall back to base questions.
        return

    insert_q = text("""
        INSERT INTO candidate_questions (candidate_id, order_index, prompt, type, time_limit_sec, source)
        VALUES (:candidate_id, :order_index, :prompt, CAST(:qtype AS question_type), :time_limit_sec, 'llm')
        RETURNING candidate_question_id
    """)
    for idx, item in enumerate(generated, start=1):
        qtype = str(item.get("type", "custom")).lower().strip()
        if qtype not in ALLOWED_QTYPES:
            qtype = "custom"
        prompt = str(item.get("prompt", "")).strip()
        if not prompt:
            continue
        db.execute(
            insert_q,
            {
                "candidate_id": candidate_id,
                "order_index": idx,
                "prompt": prompt,
                "qtype": qtype,
                "time_limit_sec": item.get("time_limit_sec"),
            },
        )
    db.commit()


def _questions_for_candidate(db: Session, candidate_id: str, job_id: str, attempt_no: int | None = None):
    if attempt_no is not None and attempt_no > 0:
        personalized = db.execute(
            text("""
                SELECT candidate_question_id AS question_id, order_index, prompt, type, time_limit_sec
                FROM candidate_questions
                WHERE candidate_id = :candidate_id
                  AND attempt_no = :attempt_no
                ORDER BY order_index
            """),
            {"candidate_id": candidate_id, "attempt_no": attempt_no},
        ).mappings().all()
        if personalized:
            return personalized
        # If an attempt number was requested but no questions exist for it,
        # fall through to job-level questions instead of reusing an older attempt.

    return db.execute(
        text("""
            SELECT question_id, order_index, prompt, type, time_limit_sec
            FROM questions
            WHERE job_id = :job_id
            ORDER BY order_index
        """),
        {"job_id": job_id},
    ).mappings().all()

@app.post("/admin/jobs")
def create_job(payload: JobCreate, db: Session = Depends(get_db), user=Depends(recruiter_user)):
    _ensure_jobs_ownership(db)
    q = text("""
        INSERT INTO jobs (title, description, created_by_user_id)
        VALUES (:title, :description, :uid)
        RETURNING job_id
    """)
    job_id = db.execute(q, {**payload.model_dump(), "uid": str(user["user_id"])}).scalar_one()
    db.commit()
    return {"job_id": str(job_id)}


@app.post("/admin/jobs/{job_id}/questions")
def add_question(job_id: str, payload: QuestionCreate, db: Session = Depends(get_db), user=Depends(recruiter_user)):
    _require_owned_job(db, job_id, str(user["user_id"]))
    if payload.qtype not in ALLOWED_QTYPES:
        raise HTTPException(status_code=400, detail=f"Invalid type '{payload.qtype}'")

    q = text("""
        INSERT INTO questions (job_id, order_index, prompt, type, time_limit_sec)
        VALUES (:job_id, :order_index, :prompt, CAST(:qtype AS question_type), :time_limit_sec)
        RETURNING question_id
    """)
    try:
        question_id = db.execute(q, {
            "job_id": job_id,
            "order_index": payload.order_index,
            "prompt": payload.prompt,
            "qtype": payload.qtype,
            "time_limit_sec": payload.time_limit_sec,
        }).scalar_one()
        db.commit()
        return {"question_id": str(question_id)}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/admin/jobs")
def list_jobs(db: Session = Depends(get_db), user=Depends(recruiter_user)):
    _ensure_jobs_ownership(db)
    rows = db.execute(text("""
        SELECT
          j.job_id,
          j.title,
          j.description,
          j.created_at,
          COUNT(c.candidate_id) AS candidate_count,
          COUNT(*) FILTER (WHERE a.submitted_at IS NOT NULL) AS submitted_answers
        FROM jobs j
        LEFT JOIN candidates c ON c.job_id = j.job_id
        LEFT JOIN answers a ON a.candidate_id = c.candidate_id
        WHERE j.created_by_user_id = :uid
        GROUP BY j.job_id
        ORDER BY j.created_at DESC
    """), {"uid": str(user["user_id"])}).mappings().all()
    return [
        {
            "job_id": str(r["job_id"]),
            "title": r["title"],
            "description": r["description"],
            "created_at": r["created_at"],
            "candidate_count": int(r["candidate_count"] or 0),
            "submitted_answers": int(r["submitted_answers"] or 0),
        }
        for r in rows
    ]


@app.get("/admin/jobs/{job_id}")
def get_job(job_id: str, db: Session = Depends(get_db), user=Depends(recruiter_user)):
    r = _require_owned_job(db, job_id, str(user["user_id"]))
    cnt = db.execute(
        text("SELECT COUNT(*) FROM candidates WHERE job_id=:job_id"),
        {"job_id": job_id},
    ).scalar_one()
    return {
        "job_id": str(r["job_id"]),
        "title": r["title"],
        "description": r["description"],
        "created_at": r["created_at"],
        "candidate_count": int(cnt or 0),
    }


@app.get("/admin/jobs/{job_id}/candidates")
def list_candidates(job_id: str, db: Session = Depends(get_db), user=Depends(recruiter_user)):
    _require_owned_job(db, job_id, str(user["user_id"]))
    _ensure_interview_columns(db)

    rows = db.execute(
        text("""
            SELECT
              c.candidate_id,
              c.job_id,
              c.full_name,
              c.email,
              c.status,
              c.created_at,
              c.interview_score_json,
              CAST(c.interview_score_json->'overall'->>'score' AS numeric) AS totalscore,
              COUNT(DISTINCT a.answer_id) FILTER (WHERE a.submitted_at IS NOT NULL) AS answered_count,
              COUNT(DISTINCT cl.cheat_log_id) AS cheat_flags
            FROM candidates c
            LEFT JOIN answers a ON a.candidate_id = c.candidate_id
            LEFT JOIN cheat_logs cl ON cl.candidate_id = c.candidate_id
            WHERE c.job_id = :job_id
            GROUP BY c.candidate_id, c.interview_score_json
            ORDER BY c.created_at DESC
        """),
        {"job_id": job_id},
    ).mappings().all()

    return [
        {
            "candidate_id": str(r["candidate_id"]),
            "job_id": str(r["job_id"]),
            "full_name": r["full_name"],
            "email": r["email"],
            "status": r["status"],
            "created_at": r["created_at"],
            "answered_count": int(r["answered_count"] or 0),
            "cheat_flags": int(r["cheat_flags"] or 0),
            "interview_score": r["interview_score_json"],
            "totalscore": float(r["totalscore"]) if r["totalscore"] is not None else None,
        }
        for r in rows
    ]


@app.post("/admin/jobs/{job_id}/candidates")
def create_candidate(job_id: str, payload: CandidateCreateRequest, db: Session = Depends(get_db), user=Depends(recruiter_user)):
    _require_owned_job(db, job_id, str(user["user_id"]))
    q = text("""
        INSERT INTO candidates (job_id, full_name, email)
        VALUES (:job_id, :full_name, :email)
        RETURNING candidate_id
    """)
    cid = db.execute(
        q,
        {"job_id": job_id, "full_name": payload.full_name, "email": str(payload.email) if payload.email else None},
    ).scalar_one()
    db.commit()
    return {"candidate_id": str(cid)}


@app.delete("/admin/jobs/{job_id}/candidates/{candidate_id}")
def delete_candidate(
    job_id: str,
    candidate_id: str,
    db: Session = Depends(get_db),
    user=Depends(recruiter_user),
):
    """
    Remove a candidate from a job.

    Per UI requirement, also deletes any personalized questions in candidate_questions.
    """
    _ensure_candidate_questions_table(db)
    _require_owned_job(db, job_id, str(user["user_id"]))

    owned = db.execute(
        text("SELECT 1 FROM candidates WHERE candidate_id=:cid AND job_id=:jid"),
        {"cid": candidate_id, "jid": job_id},
    ).first()
    if not owned:
        raise HTTPException(status_code=404, detail="Candidate not found for this job")

    try:
        db.execute(
            text("DELETE FROM candidate_questions WHERE candidate_id=:cid"),
            {"cid": candidate_id},
        )
        db.execute(
            text("DELETE FROM candidates WHERE candidate_id=:cid AND job_id=:jid"),
            {"cid": candidate_id, "jid": job_id},
        )
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

    return {"status": "deleted", "candidate_id": str(candidate_id)}


@app.get("/admin/candidates/{candidate_id}")
def get_candidate(candidate_id: str, db: Session = Depends(get_db), user=Depends(recruiter_user)):
    _ensure_interview_columns(db)
    r = db.execute(
        text("""
            SELECT c.candidate_id, c.job_id, c.full_name, c.email, c.status, c.created_at, j.title AS job_title,
                   c.interview_attempts, c.interview_score_json
            FROM candidates c
            JOIN jobs j ON j.job_id = c.job_id
            WHERE c.candidate_id = :candidate_id
              AND j.created_by_user_id = :uid
        """),
        {"candidate_id": candidate_id, "uid": str(user["user_id"])},
    ).mappings().first()
    if not r:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return {
        "candidate_id": str(r["candidate_id"]),
        "job_id": str(r["job_id"]),
        "job_title": r["job_title"],
        "full_name": r["full_name"],
        "email": r["email"],
        "status": r["status"],
        "created_at": r["created_at"],
        "interview_attempts": int(r["interview_attempts"] or 0),
        "interview_score": r["interview_score_json"],
    }


@app.get("/admin/candidates/{candidate_id}/answers")
def get_candidate_answers(candidate_id: str, db: Session = Depends(get_db), user=Depends(recruiter_user)):
    _ensure_candidate_questions_table(db)
    owned = db.execute(
        text("""
            SELECT 1
            FROM candidates c
            JOIN jobs j ON j.job_id = c.job_id
            WHERE c.candidate_id=:cid AND j.created_by_user_id=:uid
        """),
        {"cid": candidate_id, "uid": str(user["user_id"])},
    ).first()
    if not owned:
        raise HTTPException(status_code=404, detail="Candidate not found")
    rows = db.execute(
        text("""
            SELECT
              a.answer_id,
              a.question_id,
              COALESCE(cq.order_index, q.order_index) AS order_index,
              COALESCE(cq.prompt, q.prompt) AS prompt,
              COALESCE(cq.type::text, q.type::text) AS type,
              a.response_text,
              a.response_audio_s3_key,
              a.response_video_s3_key,
              a.score_json,
              a.started_at,
              a.submitted_at
            FROM answers a
            LEFT JOIN candidate_questions cq ON cq.candidate_question_id = a.question_id
            LEFT JOIN questions q ON q.question_id = a.question_id
            WHERE a.candidate_id = :candidate_id
            ORDER BY order_index
        """),
        {"candidate_id": candidate_id},
    ).mappings().all()
    return [
        {
            "answer_id": str(r["answer_id"]),
            "question_id": str(r["question_id"]),
            "order_index": r["order_index"],
            "prompt": r["prompt"],
            "type": r["type"],
            "response_text": r["response_text"],
            "response_audio_s3_key": r["response_audio_s3_key"],
            "response_video_s3_key": r["response_video_s3_key"],
            "score_json": r["score_json"],
            "started_at": r["started_at"],
            "submitted_at": r["submitted_at"],
        }
        for r in rows
    ]


@app.get("/admin/candidates/{candidate_id}/cheat-logs")
def get_candidate_cheat_logs(candidate_id: str, db: Session = Depends(get_db), user=Depends(recruiter_user)):
    owned = db.execute(
        text("""
            SELECT 1
            FROM candidates c
            JOIN jobs j ON j.job_id = c.job_id
            WHERE c.candidate_id=:cid AND j.created_by_user_id=:uid
        """),
        {"cid": candidate_id, "uid": str(user["user_id"])},
    ).first()
    if not owned:
        raise HTTPException(status_code=404, detail="Candidate not found")
    rows = db.execute(
        text("""
            SELECT cheat_log_id, event_type, meta, created_at
            FROM cheat_logs
            WHERE candidate_id = :candidate_id
            ORDER BY created_at DESC
        """),
        {"candidate_id": candidate_id},
    ).mappings().all()
    return [
        {
            "cheat_log_id": str(r["cheat_log_id"]),
            "event_type": r["event_type"],
            "meta": r["meta"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


class ScoreJobRequest(BaseModel):
    rubric: list[dict[str, Any]] | None = None
    system_prompt: str | None = None
    extra_instructions: str | None = None


@app.post("/admin/jobs/{job_id}/score")
def score_job_candidates(
    job_id: str,
    payload: ScoreJobRequest | None = None,
    db: Session = Depends(get_db),
    user=Depends(recruiter_user),
):
    """
    Re-run LLM scoring for every candidate in this job that has submitted at
    least one answer. Per-answer scores go to `answers.score_json`; the overall
    score goes to `candidates.interview_score_json`. Re-runs overwrite prior
    scores so this can be used to retry after a transient LLM failure.

    Optional body:
      - rubric: list of {key?, label, weight, description?}. If omitted/empty,
        the default rubric (relevance/accuracy/completeness) is used.
      - system_prompt: overrides the default judge persona.
      - extra_instructions: appended to the user prompt for ad-hoc guidance.
    """
    _ensure_interview_columns(db)
    job = _require_owned_job(db, job_id, str(user["user_id"]))
    job_description = job.get("description") or ""

    rubric_override = payload.rubric if payload else None
    system_prompt_override = payload.system_prompt if payload else None
    extra_instructions = payload.extra_instructions if payload else None

    candidate_ids = db.execute(
        text("""
            SELECT DISTINCT a.candidate_id
            FROM answers a
            JOIN candidates c ON c.candidate_id = a.candidate_id
            WHERE c.job_id = :jid
              AND a.response_text IS NOT NULL
              AND a.response_text <> ''
        """),
        {"jid": job_id},
    ).scalars().all()

    results: list[dict] = []
    scored_count = 0

    for cid in candidate_ids:
        cid_str = str(cid)
        rows = db.execute(
            text("""
                SELECT
                  a.question_id,
                  COALESCE(cq.prompt, q.prompt) AS prompt,
                  a.response_text
                FROM answers a
                LEFT JOIN candidate_questions cq ON cq.candidate_question_id = a.question_id
                LEFT JOIN questions q ON q.question_id = a.question_id
                WHERE a.candidate_id = :cid
                  AND a.response_text IS NOT NULL
                  AND a.response_text <> ''
            """),
            {"cid": cid_str},
        ).mappings().all()

        if not rows:
            results.append({"candidate_id": cid_str, "status": "skipped", "reason": "no answers"})
            continue

        items = [
            {
                "question_id": str(r["question_id"]),
                "prompt": r["prompt"] or "",
                "transcript": r["response_text"] or "",
            }
            for r in rows
        ]

        try:
            scores = score_interview_answers(
                job_description=job_description,
                items=items,
                rubric=rubric_override,
                system_prompt=system_prompt_override,
                extra_instructions=extra_instructions,
            )
        except Exception as e:
            results.append({"candidate_id": cid_str, "status": "error", "reason": str(e)})
            continue

        for q in scores.get("questions", []) or []:
            qid = str(q.get("question_id", "")).strip()
            if not qid:
                continue
            db.execute(
                text("""
                    UPDATE answers
                    SET score_json = CAST(:sj AS jsonb)
                    WHERE candidate_id = :cid AND question_id = :qid
                """),
                {"sj": json.dumps(q), "cid": cid_str, "qid": qid},
            )

        db.execute(
            text("""
                UPDATE candidates
                SET interview_score_json = CAST(:js AS jsonb),
                    status = 'completed'
                WHERE candidate_id = :cid
            """),
            {"js": json.dumps(scores), "cid": cid_str},
        )
        db.commit()

        overall_score = (scores.get("overall") or {}).get("score")
        results.append({
            "candidate_id": cid_str,
            "status": "scored",
            "score": overall_score,
        })
        scored_count += 1

    return {
        "job_id": job_id,
        "scored_count": scored_count,
        "total_eligible": len(candidate_ids),
        "results": results,
    }


@app.post("/admin/jobs/{job_id}/candidates/{candidate_id}/generate-questions")
def generate_questions_for_candidate(
    job_id: str,
    candidate_id: str,
    payload: GenerateCandidateQuestionsRequest,
    db: Session = Depends(get_db),
    user=Depends(recruiter_user),
):
    _ensure_candidate_questions_table(db)
    job = _require_owned_job(db, job_id, str(user["user_id"]))

    candidate = db.execute(
        text("SELECT candidate_id FROM candidates WHERE candidate_id=:candidate_id AND job_id=:job_id"),
        {"candidate_id": candidate_id, "job_id": job_id},
    ).mappings().first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found for this job")

    generated = generate_candidate_questions(
        job_description=job["description"] or "",
        resume_text=payload.resume_text,
        question_count=payload.question_count,
    )
    if not generated:
        raise HTTPException(status_code=502, detail="LLM returned no questions")

    db.execute(
        text("DELETE FROM candidate_questions WHERE candidate_id=:candidate_id"),
        {"candidate_id": candidate_id},
    )

    insert_q = text("""
        INSERT INTO candidate_questions (candidate_id, order_index, prompt, type, time_limit_sec, source)
        VALUES (:candidate_id, :order_index, :prompt, CAST(:qtype AS question_type), :time_limit_sec, 'llm')
        RETURNING candidate_question_id
    """)
    question_ids = []
    for idx, item in enumerate(generated, start=1):
        qtype = item.get("type", "custom")
        if qtype not in ALLOWED_QTYPES:
            qtype = "custom"
        qid = db.execute(
            insert_q,
            {
                "candidate_id": candidate_id,
                "order_index": idx,
                "prompt": item.get("prompt", "").strip(),
                "qtype": qtype,
                "time_limit_sec": item.get("time_limit_sec"),
            },
        ).scalar_one()
        question_ids.append(str(qid))
    db.commit()

    return {"candidate_id": candidate_id, "count": len(question_ids), "question_ids": question_ids}


@app.post("/admin/jobs/{job_id}/candidates/invite")
def invite_candidate(job_id: str, payload: CandidateInvite, db: Session = Depends(get_db), user=Depends(recruiter_user)):
    job = _require_owned_job(db, job_id, str(user["user_id"]))
    jti = str(uuid4())
    expires_at = datetime.now(timezone.utc)
    expires_at_ts = expires_at  # store current, but token carries exp; we store expires below

    q = text("""
        INSERT INTO candidates (job_id, full_name, email, link_jti, link_expires_at)
        VALUES (:job_id, :full_name, :email, :link_jti, :link_expires_at)
        RETURNING candidate_id
    """)
    candidate_id = db.execute(q, {
        "job_id": job_id,
        "full_name": payload.full_name,
        "email": str(payload.email) if payload.email else None,
        "link_jti": jti,
        "link_expires_at": datetime.now(timezone.utc),  # will be checked against token exp in practice
    }).scalar_one()
    db.commit()

    token = create_candidate_token(str(candidate_id), job_id, jti, payload.link_expires_minutes)
    link = _candidate_invite_url(token)
    email_sent, email_err = _maybe_send_invite_email(
        to_email=str(payload.email) if payload.email else None,
        full_name=payload.full_name,
        invite_url=link,
        job_title=job.get("title"),
    )
    return {
        "candidate_id": str(candidate_id),
        "link": link,
        "token": token,
        "email_sent": email_sent,
        "email_error": email_err or None,
    }


@app.post("/admin/jobs/{job_id}/candidates/{candidate_id}/invite")
def invite_existing_candidate(
    job_id: str,
    candidate_id: str,
    payload: CandidateInvite,
    db: Session = Depends(get_db),
    user=Depends(recruiter_user),
):
    job = _require_owned_job(db, job_id, str(user["user_id"]))
    c = db.execute(
        text("SELECT candidate_id, job_id, full_name, email FROM candidates WHERE candidate_id=:cid"),
        {"cid": candidate_id},
    ).mappings().first()
    if not c or str(c["job_id"]) != str(job_id):
        raise HTTPException(status_code=404, detail="Candidate not found for this job")

    jti = str(uuid4())
    db.execute(
        text("""
            UPDATE candidates
            SET link_jti=:jti, link_expires_at=:exp, status='invited'
            WHERE candidate_id=:cid
        """),
        {"cid": candidate_id, "jti": jti, "exp": datetime.now(timezone.utc)},
    )
    db.commit()

    token = create_candidate_token(candidate_id, job_id, jti, payload.link_expires_minutes)
    link = _candidate_invite_url(token)
    to_email = str(payload.email) if payload.email else c.get("email")
    email_sent, email_err = _maybe_send_invite_email(
        to_email=to_email,
        full_name=payload.full_name or (c.get("full_name") or "Candidate"),
        invite_url=link,
        job_title=job.get("title"),
    )
    return {
        "candidate_id": candidate_id,
        "link": link,
        "token": token,
        "email_sent": email_sent,
        "email_error": email_err or None,
    }


def _derive_full_name_from_filename(filename: str) -> str:
    base = Path(filename).name
    stem = Path(base).stem
    # Convert common separators into spaces: "john_doe" -> "john doe"
    cleaned = re.sub(r"[_\-\.\s]+", " ", stem).strip()
    if not cleaned:
        cleaned = "Candidate"
    # Light capitalization (avoid forcing fully-capitalized names)
    return " ".join([p[:1].upper() + p[1:] for p in cleaned.split(" ") if p])


def _safe_s3_key_component(name: str) -> str:
    # Avoid path traversal and weird characters.
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(name).name)


def _normalize_prompt_for_compare(text: str) -> str:
    t = (text or "").strip().lower()
    # Collapse non-alnum chars so near-identical phrasing compares reliably.
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@app.post("/admin/jobs/{job_id}/candidates/import-folder")
async def import_candidates_from_folder(
    job_id: str,
    files: list[UploadFile] = File(...),
    question_count: int = Form(default=5),
    link_expires_minutes: int = Form(default=48 * 60),
    send_email: bool = Form(default=False),
    db: Session = Depends(get_db),
    user=Depends(recruiter_user),
):
    """
    Bulk import:
    1) Extract resume text from each uploaded CV (.pdf/.docx)
    2) Store parsed resume text on the candidate (questions are generated lazily when the link is opened)
    3) Create candidate rows
    4) Generate invite links for each candidate
    """
    try:
        if question_count < 3 or question_count > 12:
            raise HTTPException(status_code=400, detail="question_count must be between 3 and 12")

        _ensure_candidate_questions_table(db)
        _ensure_candidate_resume_columns(db)

        job = _require_owned_job(db, job_id, str(user["user_id"]))
        job_description = job["description"] or ""

        created: list[dict] = []
        for upload in files:
            # Skip hidden/system files if user picked a folder.
            if upload.filename and upload.filename.startswith("."):
                continue

            filename = upload.filename or "resume"
            full_name = _derive_full_name_from_filename(filename)

            cv_bytes = await upload.read()
            if not cv_bytes:
                continue

            raw_text = extract_resume_text(cv_bytes, filename=filename)
            if not raw_text.strip():
                raise HTTPException(
                    status_code=400,
                    detail=f"Could not extract text from {filename}. If it's a scanned PDF, OCR will be needed.",
                )
            parsed_resume = parse_resume_to_markdown(resume_text=raw_text[:12000])
            if not parsed_resume.strip():
                raise HTTPException(
                    status_code=400,
                    detail=f"Could not parse resume from {filename}. If it's a scanned PDF, OCR will be needed.",
                )
            email_addr = extract_email_from_text(parsed_resume) or extract_email_from_text(raw_text)

            jti = str(uuid4())
            candidate_id = db.execute(
                text("""
                    INSERT INTO candidates (job_id, full_name, email, link_jti, link_expires_at, status, resume_text, cv_s3_key)
                    VALUES (:job_id, :full_name, :email, :link_jti, :link_expires_at, 'invited', :resume_text, :cv_s3_key)
                    RETURNING candidate_id
                """),
                {
                    "job_id": job_id,
                    "full_name": full_name,
                    "email": email_addr,
                    "link_jti": jti,
                    "link_expires_at": datetime.now(timezone.utc),
                    "resume_text": parsed_resume[:12000],
                    "cv_s3_key": None,
                },
            ).scalar_one()
            db.commit()

            # Upload CV to MinIO so you still have the file associated with the candidate.
            safe_name = _safe_s3_key_component(filename)
            s3_key = f"cvs/{job_id}/{candidate_id}/{uuid4()}_{safe_name}"
            upload_bytes(
                bucket=S3_BUCKET_CVS,
                key=s3_key,
                content_type=upload.content_type or "application/octet-stream",
                data=cv_bytes,
            )
            # Persist CV pointer for later (optional, but useful for debugging/admin).
            db.execute(
                text("UPDATE candidates SET cv_s3_key=:k WHERE candidate_id=:cid"),
                {"k": s3_key, "cid": candidate_id},
            )
            db.commit()

            token = create_candidate_token(str(candidate_id), job_id, jti, link_expires_minutes)
            link = _candidate_invite_url(token)
            if send_email:
                email_sent, email_err = _maybe_send_invite_email(
                    to_email=email_addr,
                    full_name=full_name,
                    invite_url=link,
                    job_title=job.get("title"),
                )
            else:
                email_sent, email_err = False, None
            created.append(
                {
                    "candidate_id": str(candidate_id),
                    "full_name": full_name,
                    "email": email_addr,
                    "link": link,
                    "token": token,
                    "email_sent": email_sent,
                    "email_error": email_err or None,
                }
            )

        return {"created_count": len(created), "candidates": created}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

def _auth_candidate(token: str, db: Session):
    _ensure_interview_columns(db)
    try:
        claims = verify_candidate_token(token)
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid/expired token: {e}")

    candidate_id = claims.get("sub")
    job_id = claims.get("job_id")
    jti = claims.get("jti")

    c = db.execute(
        text("""
            SELECT candidate_id, job_id, full_name, email, link_jti, interview_attempts, status, resume_text
            FROM candidates WHERE candidate_id=:cid
        """),
        {"cid": candidate_id},
    ).mappings().first()

    if not c:
        raise HTTPException(status_code=404, detail="Candidate not found")

    if str(c["job_id"]) != str(job_id):
        raise HTTPException(status_code=401, detail="Token job mismatch")

    if c["link_jti"] != jti:
        raise HTTPException(status_code=401, detail="Token revoked/rotated")

    return claims, c

@app.get("/candidate/session")
def candidate_session(token: str, db: Session = Depends(get_db)):
    claims, c = _auth_candidate(token, db)
    _ensure_candidate_questions_table(db)
    _ensure_candidate_resume_columns(db)
    # Return current attempt's questions (attempt_no = interview_attempts).
    used = int(c.get("interview_attempts") or 0)
    remaining = max(0, MAX_INTERVIEW_ATTEMPTS - used)
    status = str(c.get("status") or "invited")
    # Candidate can start a new attempt only if they have remaining attempts
    # and are NOT currently mid-interview (status != 'in_progress').
    can_start = remaining > 0 and status != "in_progress"

    qs = _questions_for_candidate(db, str(c["candidate_id"]), str(c["job_id"]), attempt_no=used)

    return {
        "candidate": {
            "candidate_id": str(c["candidate_id"]),
            "full_name": c["full_name"],
            "email": c["email"],
            "job_id": str(c["job_id"]),
        },
        "interview": {
            "attempts_used": used,
            "max_attempts": MAX_INTERVIEW_ATTEMPTS,
            "attempts_remaining": remaining,
            "can_start": can_start,
            "status": status,
        },
        "questions": [
            {
                "question_id": str(r["question_id"]),
                "order_index": r["order_index"],
                "prompt": r["prompt"],
                "type": r["type"],
                "time_limit_sec": r["time_limit_sec"],
            }
            for r in qs
        ],
    }


@app.post("/candidate/interview/start")
def start_interview(payload: StartInterviewRequest, db: Session = Depends(get_db)):
    """
    Consume an attempt as soon as the candidate starts the interview.
    This prevents candidates from abandoning mid-interview to avoid spending an attempt.
    """
    _ensure_interview_columns(db)
    _ensure_candidate_questions_table(db)
    _ensure_candidate_resume_columns(db)
    claims, c = _auth_candidate(payload.token, db)
    candidate_id = str(c["candidate_id"])

    # Each click on "Start Interview" consumes an attempt (up to MAX_INTERVIEW_ATTEMPTS).
    # Frontend disables the button while starting to prevent accidental double-clicks.
    used = int(c.get("interview_attempts") or 0)
    if used >= MAX_INTERVIEW_ATTEMPTS:
        raise HTTPException(status_code=403, detail="Maximum interview attempts reached")

    db.execute(
        text("""
            UPDATE candidates
            SET interview_attempts = COALESCE(interview_attempts, 0) + 1,
                interview_started_jti = link_jti,
                interview_started_at = now(),
                status = 'in_progress'
            WHERE candidate_id = :cid
        """),
        {"cid": candidate_id},
    )
    db.commit()

    used2 = used + 1

    # Generate fresh questions for this attempt.
    # Uses resume_text if available, otherwise generates from job description alone.
    resume_text = str(c.get("resume_text") or "").strip()

    prior_rows = db.execute(
        text("""
            SELECT prompt
            FROM candidate_questions
            WHERE candidate_id = :cid
              AND attempt_no < :attempt_no
            ORDER BY created_at DESC
            LIMIT 100
        """),
        {"cid": candidate_id, "attempt_no": used2},
    ).mappings().all()
    prior_prompts = [str(r.get("prompt") or "").strip() for r in prior_rows if str(r.get("prompt") or "").strip()]

    job_row = db.execute(
        text("SELECT description FROM jobs WHERE job_id = :jid"),
        {"jid": str(c["job_id"])},
    ).mappings().first()
    job_description = (job_row or {}).get("description") or ""

    prior_norm = {_normalize_prompt_for_compare(p) for p in prior_prompts}
    accepted: list[dict[str, Any]] = []
    seen_norm: set[str] = set()

    # Retry generation to reduce duplicates across attempts.
    for _ in range(3):
        needed = 5 - len(accepted)
        if needed <= 0:
            break
        generated = generate_candidate_questions(
            job_description=job_description,
            resume_text=resume_text[:12000] if resume_text else "",
            question_count=max(needed, 5),
            attempt_no=used2,
            prior_questions=prior_prompts + [str(x.get("prompt") or "") for x in accepted],
        )
        for item in generated:
            prompt = str(item.get("prompt") or "").strip()
            if not prompt:
                continue
            norm = _normalize_prompt_for_compare(prompt)
            if not norm or norm in prior_norm or norm in seen_norm:
                continue
            seen_norm.add(norm)
            accepted.append(item)
            if len(accepted) >= 5:
                break

    if accepted:
        db.execute(
            text("DELETE FROM candidate_questions WHERE candidate_id=:cid AND attempt_no=:a"),
            {"cid": candidate_id, "a": used2},
        )
        insert_q = text("""
            INSERT INTO candidate_questions (candidate_id, attempt_no, order_index, prompt, type, time_limit_sec, source)
            VALUES (:candidate_id, :attempt_no, :order_index, :prompt, CAST(:qtype AS question_type), :time_limit_sec, 'llm')
            RETURNING candidate_question_id
        """)
        for idx, item in enumerate(accepted[:5], start=1):
            qtype = str(item.get("type", "custom")).lower().strip()
            if qtype not in ALLOWED_QTYPES:
                qtype = "custom"
            prompt = str(item.get("prompt", "")).strip()
            if not prompt:
                continue
            db.execute(
                insert_q,
                {
                    "candidate_id": candidate_id,
                    "attempt_no": used2,
                    "order_index": idx,
                    "prompt": prompt,
                    "qtype": qtype,
                    "time_limit_sec": item.get("time_limit_sec"),
                },
            )
        db.commit()

    remaining = max(0, MAX_INTERVIEW_ATTEMPTS - used2)
    return {
        "status": "started",
        "candidate_id": candidate_id,
        "attempts_used": used2,
        "max_attempts": MAX_INTERVIEW_ATTEMPTS,
        "attempts_remaining": remaining,
    }

@app.post("/candidate/answers/start", response_model=AnswerStartResponse)
def start_answer(payload: AnswerStartRequest, db: Session = Depends(get_db)):
    claims, c = _auth_candidate(payload.token, db)
    candidate_id = str(c["candidate_id"])
    job_id = str(c["job_id"])
    _ensure_candidate_questions_table(db)

    # Ensure question belongs to this job
    qrow = db.execute(
        text("""
            SELECT candidate_question_id AS question_id
            FROM candidate_questions
            WHERE candidate_question_id=:qid AND candidate_id=:cid
            UNION ALL
            SELECT question_id
            FROM questions
            WHERE question_id=:qid AND job_id=:jid
            LIMIT 1
        """),
        {"qid": payload.question_id, "cid": candidate_id, "jid": job_id},
    ).mappings().first()
    if not qrow:
        raise HTTPException(status_code=404, detail="Question not found for this job")

    # Upsert answer row (one per candidate+question)
    upsert = text("""
        INSERT INTO answers (candidate_id, question_id, started_at)
        VALUES (:candidate_id, :question_id, now())
        ON CONFLICT (candidate_id, question_id)
        DO UPDATE SET started_at = COALESCE(answers.started_at, now())
        RETURNING answer_id
    """)
    answer_id = db.execute(
        upsert,
        {"candidate_id": candidate_id, "question_id": payload.question_id},
    ).scalar_one()
    db.commit()

    # Where the frontend will upload the audio
    key = f"responses/{job_id}/{candidate_id}/{answer_id}_{payload.filename}"
    upload_url = presign_put(
        bucket=S3_BUCKET_RESPONSES,
        key=key,
        content_type=payload.content_type,
        expires_sec=900
    )

    return {
        "answer_id": str(answer_id),
        "upload_url": upload_url,
        "s3_bucket": S3_BUCKET_RESPONSES,
        "s3_key": key,
    }

@app.post("/candidate/answers/submit")
def submit_answer(payload: AnswerSubmitRequest, db: Session = Depends(get_db)):
    claims, c = _auth_candidate(payload.token, db)
    candidate_id = str(c["candidate_id"])
    job_id = str(c["job_id"])
    _ensure_candidate_questions_table(db)

    # Ensure question belongs to this job
    qrow = db.execute(
        text("""
            SELECT candidate_question_id AS question_id
            FROM candidate_questions
            WHERE candidate_question_id=:qid AND candidate_id=:cid
            UNION ALL
            SELECT question_id
            FROM questions
            WHERE question_id=:qid AND job_id=:jid
            LIMIT 1
        """),
        {"qid": payload.question_id, "cid": candidate_id, "jid": job_id},
    ).mappings().first()
    if not qrow:
        raise HTTPException(status_code=404, detail="Question not found for this job")

    # Ensure answer row exists (start can be implicit)
    upsert = text("""
        INSERT INTO answers (candidate_id, question_id, started_at)
        VALUES (:candidate_id, :question_id, now())
        ON CONFLICT (candidate_id, question_id)
        DO UPDATE SET started_at = COALESCE(answers.started_at, now())
        RETURNING answer_id
    """)
    answer_id = db.execute(upsert, {"candidate_id": candidate_id, "question_id": payload.question_id}).scalar_one()

    upd = text("""
        UPDATE answers
        SET response_text = COALESCE(:response_text, response_text),
            response_audio_s3_key = COALESCE(:response_audio_s3_key, response_audio_s3_key),
            submitted_at = now()
        WHERE answer_id = :answer_id
        RETURNING answer_id
    """)
    db.execute(upd, {
        "answer_id": answer_id,
        "response_text": payload.response_text,
        "response_audio_s3_key": payload.response_audio_s3_key,
    })
    db.commit()

    return {"answer_id": str(answer_id), "status": "submitted"}


@app.post("/candidate/interview/complete")
async def interview_complete(
    token: str = Form(...),
    meta: str = Form(...),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    """
    Upload all question videos at end of interview: saves to MinIO, transcribes (Whisper API),
    scores via LLM (per-question + overall), increments interview attempt count (max 3 per candidate).
    """
    claims, c = _auth_candidate(token, db)
    candidate_id = str(c["candidate_id"])
    job_id = str(c["job_id"])

    try:
        meta_list: list[Any] = json.loads(meta)
    except Exception:
        raise HTTPException(status_code=400, detail="meta must be valid JSON array")

    if not isinstance(meta_list, list) or len(meta_list) != len(files):
        raise HTTPException(status_code=400, detail="meta length must match number of uploaded files")

    _ensure_candidate_questions_table(db)

    job_row = db.execute(
        text("SELECT description FROM jobs WHERE job_id = :jid"),
        {"jid": job_id},
    ).mappings().first()
    job_description = (job_row or {}).get("description") or ""

    qa_for_llm: list[dict[str, Any]] = []

    for upload, m in zip(files, meta_list):
        if not isinstance(m, dict):
            raise HTTPException(status_code=400, detail="Each meta item must be an object")
        qid = str(m.get("question_id") or "").strip()
        if not qid:
            raise HTTPException(status_code=400, detail="Each meta item needs question_id")
        filename = str(m.get("filename") or upload.filename or "answer.webm")

        qrow = db.execute(
            text("""
                SELECT candidate_question_id AS question_id
                FROM candidate_questions
                WHERE candidate_question_id=:qid AND candidate_id=:cid
                UNION ALL
                SELECT question_id
                FROM questions
                WHERE question_id=:qid AND job_id=:jid
                LIMIT 1
            """),
            {"qid": qid, "cid": candidate_id, "jid": job_id},
        ).mappings().first()
        if not qrow:
            raise HTTPException(status_code=400, detail=f"Invalid question_id for this interview: {qid}")

        data = await upload.read()
        if not data:
            raise HTTPException(status_code=400, detail=f"Empty upload for question {qid}")

        upsert = text("""
            INSERT INTO answers (candidate_id, question_id, started_at)
            VALUES (:candidate_id, :question_id, now())
            ON CONFLICT (candidate_id, question_id)
            DO UPDATE SET started_at = COALESCE(answers.started_at, now())
            RETURNING answer_id
        """)
        answer_id = db.execute(upsert, {"candidate_id": candidate_id, "question_id": qid}).scalar_one()

        safe_fn = _safe_s3_key_component(filename)
        s3_key = f"responses/{job_id}/{candidate_id}/{answer_id}_{safe_fn}"
        upload_bytes(
            bucket=S3_BUCKET_RESPONSES,
            key=s3_key,
            content_type=upload.content_type or "video/webm",
            data=data,
        )

        try:
            transcript = transcribe_media_bytes(data=data, filename=filename)
        except Exception as e:
            transcript = f"[Transcription failed: {e}]"

        prompt_text = db.execute(
            text("""
                SELECT prompt FROM candidate_questions
                WHERE candidate_question_id = :qid AND candidate_id = :cid
                UNION ALL
                SELECT prompt FROM questions
                WHERE question_id = :qid AND job_id = :jid
                LIMIT 1
            """),
            {"qid": qid, "cid": candidate_id, "jid": job_id},
        ).scalar_one_or_none()
        if not prompt_text:
            prompt_text = ""

        db.execute(
            text("""
                UPDATE answers
                SET response_text = :response_text,
                    response_video_s3_key = :s3_key,
                    submitted_at = now()
                WHERE answer_id = :answer_id
            """),
            {"response_text": transcript, "s3_key": s3_key, "answer_id": answer_id},
        )

        qa_for_llm.append(
            {
                "question_id": qid,
                "prompt": str(prompt_text),
                "transcript": transcript,
            }
        )

    if not qa_for_llm:
        raise HTTPException(status_code=400, detail="No answers to process")

    # Scoring shouldn't block a completed upload. If the LLM call fails,
    # still mark the attempt as completed and return an error payload.
    score_error: str | None = None
    try:
        scores = score_interview_answers(job_description=job_description, items=qa_for_llm)
    except Exception as e:
        score_error = str(e)
        scores = {
            "overall": {"score": None, "summary": "Scoring failed"},
            "questions": [],
            "error": score_error,
        }

    for q in scores.get("questions", []) or []:
        qid = str(q.get("question_id", "")).strip()
        if not qid:
            continue
        db.execute(
            text("""
                UPDATE answers
                SET score_json = CAST(:sj AS jsonb)
                WHERE candidate_id = :cid AND question_id = :qid
            """),
            {"sj": json.dumps(q), "cid": candidate_id, "qid": qid},
        )

    db.execute(
        text("""
            UPDATE candidates
            SET interview_score_json = CAST(:js AS jsonb),
                status = 'completed'
            WHERE candidate_id = :cid
        """),
        {"js": json.dumps(scores), "cid": candidate_id},
    )
    db.commit()

    return {"status": "completed", "scores": scores}


@app.get("/candidate/progress")
def candidate_progress(token: str, db: Session = Depends(get_db)):
    claims, c = _auth_candidate(token, db)
    candidate_id = str(c["candidate_id"])
    job_id = str(c["job_id"])
    _ensure_candidate_questions_table(db)

    personalized_exists = db.execute(
        text("SELECT 1 FROM candidate_questions WHERE candidate_id=:cid LIMIT 1"),
        {"cid": candidate_id},
    ).first()
    if personalized_exists:
        rows = db.execute(text("""
            SELECT
              cq.candidate_question_id AS question_id, cq.order_index, cq.prompt, cq.type, cq.time_limit_sec,
              a.answer_id, a.started_at, a.submitted_at
            FROM candidate_questions cq
            LEFT JOIN answers a
              ON a.question_id = cq.candidate_question_id AND a.candidate_id = :cid
            WHERE cq.candidate_id = :cid
            ORDER BY cq.order_index
        """), {"cid": candidate_id}).mappings().all()
    else:
        rows = db.execute(text("""
            SELECT
              q.question_id, q.order_index, q.prompt, q.type, q.time_limit_sec,
              a.answer_id, a.started_at, a.submitted_at
            FROM questions q
            LEFT JOIN answers a
              ON a.question_id = q.question_id AND a.candidate_id = :cid
            WHERE q.job_id = :jid
            ORDER BY q.order_index
        """), {"cid": candidate_id, "jid": job_id}).mappings().all()

    def status(r):
        if not r["answer_id"]:
            return "not_started"
        if r["submitted_at"]:
            return "submitted"
        return "in_progress"

    return {
        "candidate_id": candidate_id,
        "job_id": job_id,
        "items": [
            {
                "question_id": str(r["question_id"]),
                "order_index": r["order_index"],
                "prompt": r["prompt"],
                "type": r["type"],
                "time_limit_sec": r["time_limit_sec"],
                "answer_id": str(r["answer_id"]) if r["answer_id"] else None,
                "started_at": r["started_at"],
                "submitted_at": r["submitted_at"],
                "status": status(r),
            }
            for r in rows
        ],
    }

@app.post("/candidate/cheat-log")
def cheat_log(payload: CheatLogRequest, db: Session = Depends(get_db)):
    claims, c = _auth_candidate(payload.token, db)
    candidate_id = str(c["candidate_id"])

    meta = payload.meta or {}
    q = text("""
        INSERT INTO cheat_logs (candidate_id, event_type, meta)
        VALUES (:candidate_id, :event_type, CAST(:meta AS jsonb))
        RETURNING cheat_log_id
    """)
    cheat_log_id = db.execute(q, {
        "candidate_id": candidate_id,
        "event_type": payload.event_type,
        "meta": json.dumps(meta),
    }).scalar_one()
    db.commit()

    return {"cheat_log_id": str(cheat_log_id)}



@app.post("/files/presign-upload")
def presign_upload(payload: PresignUpload):
    kind = payload.kind.lower()
    if kind == "cv":
        bucket = S3_BUCKET_CVS
        prefix = "cvs"
    elif kind == "response":
        bucket = S3_BUCKET_RESPONSES
        prefix = "responses"
    elif kind == "tts":
        bucket = S3_BUCKET_TTS
        prefix = "tts"
    else:
        raise HTTPException(status_code=400, detail="kind must be one of: cv, response, tts")

    key = f"{prefix}/{payload.job_id}/{payload.candidate_id}/{uuid4()}_{payload.filename}"
    url = presign_put(bucket=bucket, key=key, content_type=payload.content_type, expires_sec=900)
    return {"bucket": bucket, "key": key, "url": url}


@app.post("/evaluate-question-models")
async def evaluate_models(payload: dict):
    result = evaluate_question_models(
        job_description=payload["job_description"],
        resume_text=payload["resume_text"],
        question_count=payload.get("question_count", 5),
    )

    return result


@app.post("/evaluate-scoring-models")
async def evaluate_scoring_models_endpoint(payload: dict):
    result = evaluate_scoring_models(
        job_description=payload["job_description"],
        items=payload["items"],
        rubric=payload.get("rubric"),
    )
    return result
