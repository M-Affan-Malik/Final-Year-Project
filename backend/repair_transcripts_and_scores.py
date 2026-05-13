from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import text

# Load backend/.env before importing app modules.
BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env", override=True)

from app.db import SessionLocal
from app.llm import score_interview_answers
from app.storage import s3_client
from app.transcription import transcribe_media_bytes

S3_BUCKET_RESPONSES = os.getenv("S3_BUCKET_RESPONSES", "responses")
FAILED_PREFIX = "[Transcription failed:"


def _load_failed_answers(db):
    return db.execute(
        text(
            """
            SELECT answer_id, candidate_id, question_id, response_video_s3_key
            FROM answers
            WHERE response_text LIKE :prefix
              AND response_video_s3_key IS NOT NULL
            ORDER BY submitted_at NULLS LAST, answer_id
            """
        ),
        {"prefix": f"{FAILED_PREFIX}%"},
    ).mappings().all()


def _candidate_context(db, candidate_id: str) -> dict[str, Any] | None:
    return db.execute(
        text(
            """
            SELECT c.candidate_id, c.job_id, c.status, COALESCE(j.description, '') AS job_description
            FROM candidates c
            LEFT JOIN jobs j ON j.job_id = c.job_id
            WHERE c.candidate_id = :cid
            """
        ),
        {"cid": candidate_id},
    ).mappings().first()


def _candidate_answer_items(db, candidate_id: str, job_id: str) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT
                a.question_id,
                a.response_text,
                COALESCE(cq.prompt, q.prompt, '') AS prompt
            FROM answers a
            LEFT JOIN candidate_questions cq
                ON cq.candidate_question_id = a.question_id
               AND cq.candidate_id = a.candidate_id
            LEFT JOIN questions q
                ON q.question_id = a.question_id
               AND q.job_id = :jid
            WHERE a.candidate_id = :cid
            ORDER BY a.submitted_at NULLS LAST, a.created_at, a.question_id
            """
        ),
        {"cid": candidate_id, "jid": job_id},
    ).mappings().all()

    items: list[dict[str, Any]] = []
    for row in rows:
        items.append(
            {
                "question_id": str(row["question_id"]),
                "prompt": str(row.get("prompt") or ""),
                "transcript": str(row.get("response_text") or ""),
            }
        )
    return items


def _rescore_candidate(db, candidate_id: str) -> tuple[bool, str]:
    ctx = _candidate_context(db, candidate_id)
    if not ctx:
        return False, "candidate not found"

    items = _candidate_answer_items(db, candidate_id, str(ctx["job_id"]))
    if not items:
        return False, "no answers found"

    still_failed = [it["question_id"] for it in items if it["transcript"].startswith(FAILED_PREFIX)]
    if still_failed:
        return False, f"still has failed transcripts for {len(still_failed)} answer(s)"

    scores = score_interview_answers(
        job_description=str(ctx.get("job_description") or ""),
        items=items,
    )

    # Clear stale per-answer scores, then write the fresh ones returned by the scorer.
    db.execute(
        text("UPDATE answers SET score_json = NULL WHERE candidate_id = :cid"),
        {"cid": candidate_id},
    )

    for q in scores.get("questions", []) or []:
        qid = str(q.get("question_id") or "").strip()
        if not qid:
            continue
        db.execute(
            text(
                """
                UPDATE answers
                SET score_json = CAST(:sj AS jsonb)
                WHERE candidate_id = :cid AND question_id = :qid
                """
            ),
            {"sj": json.dumps(q), "cid": candidate_id, "qid": qid},
        )

    db.execute(
        text(
            """
            UPDATE candidates
            SET interview_score_json = CAST(:js AS jsonb),
                status = 'completed'
            WHERE candidate_id = :cid
            """
        ),
        {"js": json.dumps(scores), "cid": candidate_id},
    )
    db.commit()
    overall = (scores.get("overall") or {}).get("score")
    return True, f"rescored successfully (overall={overall})"


def main() -> None:
    db = SessionLocal()
    s3 = s3_client()

    failed_rows = _load_failed_answers(db)
    print(f"Found {len(failed_rows)} failed transcript(s).")

    retranscribed_answer_ids: list[str] = []
    touched_candidates: set[str] = set()

    for row in failed_rows:
        answer_id = str(row["answer_id"])
        candidate_id = str(row["candidate_id"])
        key = str(row["response_video_s3_key"])
        filename = Path(key).name or "answer.webm"

        try:
            obj = s3.get_object(Bucket=S3_BUCKET_RESPONSES, Key=key)
            data = obj["Body"].read()
            transcript = transcribe_media_bytes(data=data, filename=filename)
            db.execute(
                text(
                    """
                    UPDATE answers
                    SET response_text = :response_text
                    WHERE answer_id = :answer_id
                    """
                ),
                {"response_text": transcript, "answer_id": answer_id},
            )
            db.commit()
            retranscribed_answer_ids.append(answer_id)
            touched_candidates.add(candidate_id)
            print(f"[TRANSCRIBED] answer={answer_id} candidate={candidate_id}")
        except Exception as e:
            db.rollback()
            print(f"[TRANSCRIBE FAIL] answer={answer_id} candidate={candidate_id}: {e}")

    print(
        f"Retranscribed {len(retranscribed_answer_ids)} answer(s) across {len(touched_candidates)} candidate(s)."
    )

    rescored = 0
    skipped = 0
    for candidate_id in sorted(touched_candidates):
        try:
            ok, message = _rescore_candidate(db, candidate_id)
            if ok:
                rescored += 1
                print(f"[RESCORED] candidate={candidate_id}: {message}")
            else:
                skipped += 1
                print(f"[RESCORE SKIP] candidate={candidate_id}: {message}")
        except Exception as e:
            db.rollback()
            skipped += 1
            print(f"[RESCORE FAIL] candidate={candidate_id}: {e}")

    print(
        f"Done. Retranscribed={len(retranscribed_answer_ids)}, candidates rescored={rescored}, candidates skipped/failed={skipped}."
    )
    db.close()


if __name__ == "__main__":
    main()
