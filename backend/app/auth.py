import os
import jwt
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

JWT_SECRET = os.getenv("JWT_SECRET", "devsecret")
JWT_ISSUER = os.getenv("JWT_ISSUER", "fyp-local")
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "candidate-link")

RECRUITER_JWT_AUDIENCE = os.getenv("RECRUITER_JWT_AUDIENCE", "recruiter-api")


def create_recruiter_token(user_id: str, expires_minutes: int = 60 * 24 * 7) -> str:
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
        "iss": JWT_ISSUER,
        "aud": RECRUITER_JWT_AUDIENCE,
        "type": "recruiter",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def verify_recruiter_token(token: str) -> Dict[str, Any]:
    return jwt.decode(
        token,
        JWT_SECRET,
        algorithms=["HS256"],
        audience=RECRUITER_JWT_AUDIENCE,
        issuer=JWT_ISSUER,
    )

def create_candidate_token(candidate_id: str, job_id: str, jti: str, expires_minutes: int) -> str:
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": candidate_id,
        "job_id": job_id,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "type": "candidate_link",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def verify_candidate_token(token: str) -> Dict[str, Any]:
    return jwt.decode(
        token,
        JWT_SECRET,
        algorithms=["HS256"],
        audience=JWT_AUDIENCE,
        issuer=JWT_ISSUER,
    )
