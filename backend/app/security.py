import hashlib, secrets
from datetime import datetime, timezone
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from .db import get_db
from .models import AppSession, User
from .config import settings

COOKIE = "__Host-ss_session" if settings.cookie_secure else "ss_session"

def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

def secret() -> str:
    return secrets.token_urlsafe(32)

def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    raw = request.cookies.get(COOKIE)
    if not raw:
        raise HTTPException(401, "Sign in required")
    session = db.query(AppSession).filter(
        AppSession.token_hash == digest(raw), AppSession.revoked_at.is_(None),
        AppSession.expires_at > datetime.now(timezone.utc)
    ).first()
    if not session:
        raise HTTPException(401, "Session expired")
    user = db.get(User, session.user_id)
    if not user:
        raise HTTPException(401, "Invalid session")
    return user

def check_origin(request: Request):
    origin = request.headers.get("origin")
    if not origin or origin.rstrip("/") != settings.frontend_url.rstrip("/"):
        raise HTTPException(403, "A trusted browser origin is required")
