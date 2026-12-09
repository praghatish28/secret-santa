import base64
import hashlib
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

from .config import settings
from .db import get_db
from .models import User, AppSession
from .security import secret, digest

router = APIRouter(prefix="/auth", tags=["auth"])
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"

@router.get("/google")
def start_google(next: str = "/"):
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(503, "Google OAuth is not configured")
    if not next.startswith("/") or next.startswith("//"):
        next = "/"
    state, nonce, verifier = secret(), secret(), secret()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    response = RedirectResponse(AUTH_URL + "?" + urlencode({
        "client_id": settings.google_client_id, "redirect_uri": settings.google_redirect_uri,
        "response_type": "code", "scope": "openid email profile", "state": state, "nonce": nonce,
        "code_challenge": challenge, "code_challenge_method": "S256", "prompt": "select_account",
    }))
    for key, value in (("ss_state", state), ("ss_nonce", nonce), ("ss_verifier", verifier), ("ss_next", next)):
        response.set_cookie(key, value, httponly=True, secure=settings.cookie_secure, samesite="lax", path="/", max_age=600)
    return response

@router.get("/google/callback")
async def google_callback(request: Request, db: Session = Depends(get_db)):
    if request.query_params.get("state") != request.cookies.get("ss_state"):
        raise HTTPException(400, "Invalid OAuth state")
    code, nonce, verifier = request.query_params.get("code"), request.cookies.get("ss_nonce"), request.cookies.get("ss_verifier")
    if not code or not nonce or not verifier:
        raise HTTPException(400, "OAuth flow expired")
    async with httpx.AsyncClient(timeout=10) as client:
        token_response = await client.post(TOKEN_URL, data={
            "code": code, "client_id": settings.google_client_id, "client_secret": settings.google_client_secret,
            "redirect_uri": settings.google_redirect_uri, "grant_type": "authorization_code", "code_verifier": verifier,
        })
    if token_response.status_code != 200:
        raise HTTPException(401, "Google authentication failed")
    try:
        claims = id_token.verify_oauth2_token(token_response.json()["id_token"], google_requests.Request(), settings.google_client_id)
    except Exception:
        raise HTTPException(401, "Invalid Google identity token")
    if claims.get("nonce") != nonce or not claims.get("email_verified") or not claims.get("sub"):
        raise HTTPException(401, "Google identity verification failed")
    user = db.query(User).filter_by(google_sub=claims["sub"]).first()
    if not user:
        user = User(google_sub=claims["sub"], email=claims["email"], name=claims.get("name") or claims["email"], avatar_url=claims.get("picture"))
        db.add(user)
    else:
        user.email, user.name, user.avatar_url = claims["email"], claims.get("name") or user.name, claims.get("picture")
    db.flush()
    raw_session = secret()
    db.add(AppSession(user_id=user.id, token_hash=digest(raw_session),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.session_ttl_days)))
    db.commit()
    cookie_name = "__Host-ss_session" if settings.cookie_secure else "ss_session"
    next_path = request.cookies.get("ss_next", "/")
    if not next_path.startswith("/") or next_path.startswith("//"):
        next_path = "/"
    response = RedirectResponse(settings.frontend_url + next_path, status_code=303)
    response.set_cookie(cookie_name, raw_session, httponly=True, secure=settings.cookie_secure, samesite="lax", path="/",
                        max_age=settings.session_ttl_days * 86400)
    for key in ("ss_state", "ss_nonce", "ss_verifier", "ss_next"):
        response.delete_cookie(key, path="/")
    return response
