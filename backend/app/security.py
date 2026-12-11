import hashlib, secrets
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from .db import get_db
from .models import AppSession, User
from .config import settings

COOKIE = "__Host-ss_session" if settings.cookie_secure else "ss_session"

def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

def secret() -> str:
    return secrets.token_urlsafe(32)

def start_session(db: Session, user: User, response: Response) -> None:
    """Create a login session for `user`, commit, and set the session cookie on `response`."""
    raw_session = secret()
    db.add(AppSession(user_id=user.id, token_hash=digest(raw_session),
                      expires_at=datetime.now(timezone.utc) + timedelta(days=settings.session_ttl_days)))
    db.commit()
    response.set_cookie(COOKIE, raw_session, httponly=True, secure=settings.cookie_secure, samesite="lax", path="/",
                        max_age=settings.session_ttl_days * 86400)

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
