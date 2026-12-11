"""Passwordless sign-up / login: we email a 6-digit code, the user types it back in."""
import hmac
import json
import secrets
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from . import notify
from .db import get_db
from .models import LoginCode, User, utcnow
from .security import check_origin, digest, start_session

router = APIRouter(prefix="/auth/email", tags=["auth"])

CODE_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5            # wrong guesses allowed per code
MAX_CODES_PER_WINDOW = 5    # codes we will send to one address...
CODE_WINDOW = timedelta(minutes=15)  # ...within this window


class StartRequest(BaseModel):
    email: EmailStr
    mode: Literal["login", "signup"]
    name: str | None = Field(default=None, max_length=160)
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class VerifyRequest(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


def _hash(email: str, code: str) -> str:
    return digest(f"{email}:{code}")


def _find_user(db: Session, email: str):
    return db.query(User).filter(func.lower(User.email) == email).first()


@router.post("/start")
def start(data: StartRequest, background: BackgroundTasks, db: Session = Depends(get_db), _=Depends(check_origin)):
    email = data.email.lower()
    existing = _find_user(db, email)
    if data.mode == "signup":
        if not data.name or len(data.name) < 2:
            raise HTTPException(422, "Please enter your full name")
        if existing:
            raise HTTPException(409, "An account with this email already exists. Log in instead.")
    elif not existing:
        raise HTTPException(404, "No account found for this email. Sign up first.")

    recent = db.query(func.count(LoginCode.id)).filter(
        LoginCode.email == email, LoginCode.created_at > utcnow() - CODE_WINDOW).scalar()
    if recent >= MAX_CODES_PER_WINDOW:
        raise HTTPException(429, "Too many codes requested. Please wait a few minutes and try again.")

    # Only the newest code works: retire any earlier unused ones.
    db.query(LoginCode).filter(LoginCode.email == email, LoginCode.consumed_at.is_(None)).update({"consumed_at": utcnow()})
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(LoginCode(
        email=email, code_hash=_hash(email, code), purpose=data.mode,
        signup_data=json.dumps({"name": data.name}) if data.mode == "signup" else None,
        expires_at=utcnow() + CODE_TTL,
    ))
    db.commit()
    name = data.name if data.mode == "signup" else existing.name
    background.add_task(notify.login_code_email, email, name, code, int(CODE_TTL.total_seconds() // 60))
    return {"sent": True, "expires_in_minutes": int(CODE_TTL.total_seconds() // 60)}


@router.post("/verify")
def verify(data: VerifyRequest, response: Response, db: Session = Depends(get_db), _=Depends(check_origin)):
    email = data.email.lower()
    login_code = (
        db.query(LoginCode)
        .filter(LoginCode.email == email, LoginCode.consumed_at.is_(None), LoginCode.expires_at > utcnow())
        .order_by(LoginCode.created_at.desc()).with_for_update().first()
    )
    if not login_code or login_code.attempts >= MAX_ATTEMPTS:
        raise HTTPException(400, "This code has expired. Request a new one.")
    if not hmac.compare_digest(login_code.code_hash, _hash(email, data.code)):
        login_code.attempts += 1
        db.commit()
        left = MAX_ATTEMPTS - login_code.attempts
        raise HTTPException(400, f"Incorrect code. {left} {'try' if left == 1 else 'tries'} left." if left else "Too many wrong tries. Request a new code.")

    login_code.consumed_at = utcnow()
    user = _find_user(db, email)
    if login_code.purpose == "signup" and not user:
        user = User(email=email, name=json.loads(login_code.signup_data or "{}").get("name") or email.split("@")[0])
        db.add(user)
        db.flush()
    if not user:
        db.commit()
        raise HTTPException(400, "Account not found. Sign up first.")
    start_session(db, user, response)
    return {"ok": True}
