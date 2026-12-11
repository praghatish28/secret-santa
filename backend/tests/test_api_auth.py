"""Module: session auth, profile, Google OAuth endpoints."""
import pytest

pytestmark = pytest.mark.api


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_me_requires_sign_in(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_returns_profile(make_user):
    asha = make_user("Asha Rao")
    me = asha.get("/api/v1/auth/me").json()
    assert me["name"] == "Asha Rao" and me["email"] == asha.user["email"]
    assert me["sign_in"] == "google" and "created_at" in me


def test_invalid_session_cookie_rejected(client):
    client.cookies.set("ss_session", "not-a-real-token")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_update_display_name(make_user):
    asha = make_user("Asha Rao")
    response = asha.patch("/api/v1/auth/me", json={"name": "  Asha R.  "})
    assert response.status_code == 200
    assert response.json()["name"] == "Asha R."
    assert asha.get("/api/v1/auth/me").json()["name"] == "Asha R."


@pytest.mark.parametrize("body", [{"name": ""}, {"name": "x" * 161}, {"name": "Ok", "email": "hack@example.com"}])
def test_update_profile_validation(make_user, body):
    assert make_user().patch("/api/v1/auth/me", json=body).status_code == 422


def test_update_profile_needs_trusted_origin(make_user):
    asha = make_user()
    response = asha.patch("/api/v1/auth/me", json={"name": "New"}, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403


def test_logout_revokes_session(make_user):
    asha = make_user()
    assert asha.post("/api/v1/auth/logout").status_code == 200
    assert asha.get("/api/v1/auth/me").status_code == 401


def test_google_start_unconfigured(client):
    assert client.get("/api/v1/auth/google", follow_redirects=False).status_code == 503


def test_google_start_redirects_with_pkce(client, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "google_client_id", "cid")
    monkeypatch.setattr(settings, "google_client_secret", "secret")
    response = client.get("/api/v1/auth/google?next=//evil.example", follow_redirects=False)
    assert response.status_code == 307
    location = response.headers["location"]
    assert location.startswith("https://accounts.google.com/") and "code_challenge_method=S256" in location
    assert response.cookies.get("ss_next").strip('"') == "/"  # open redirect blocked


def test_google_callback_rejects_bad_state(client):
    response = client.get("/api/v1/auth/google/callback?state=wrong&code=x", follow_redirects=False)
    assert response.status_code == 400


def _fake_google(monkeypatch, claims):
    """Make the OAuth callback accept a code without talking to Google."""
    from app import oauth
    from app.config import settings
    monkeypatch.setattr(settings, "google_client_id", "cid")
    monkeypatch.setattr(settings, "google_client_secret", "secret")

    class FakeResponse:
        status_code = 200
        def json(self):
            return {"id_token": "fake"}

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def post(self, *a, **k): return FakeResponse()

    monkeypatch.setattr(oauth.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(oauth.id_token, "verify_oauth2_token", lambda *a, **k: claims)


def _google_login(client):
    start = client.get("/api/v1/auth/google?next=/profile", follow_redirects=False)
    nonce = start.cookies.get("ss_nonce")
    state = start.cookies.get("ss_state")
    return nonce, lambda: client.get(f"/api/v1/auth/google/callback?state={state}&code=abc", follow_redirects=False)


def test_google_callback_creates_user_and_keeps_edited_name(client, monkeypatch):
    claims = {"sub": "google-123", "email": "neha@example.com", "email_verified": True, "name": "Neha G", "picture": "https://img"}
    _fake_google(monkeypatch, claims)
    nonce, finish = _google_login(client)
    claims["nonce"] = nonce
    response = finish()
    assert response.status_code == 303 and response.headers["location"].endswith("/profile")
    assert client.get("/api/v1/auth/me").json()["name"] == "Neha G"
    client.patch("/api/v1/auth/me", json={"name": "Neha (custom)"})
    # Signing in again must not overwrite the edited name.
    nonce, finish = _google_login(client)
    claims["nonce"] = nonce
    finish()
    assert client.get("/api/v1/auth/me").json()["name"] == "Neha (custom)"


def test_google_links_existing_email_account(client, make_user, monkeypatch):
    existing = make_user("Ravi", email="ravi@example.com", google=False)
    claims = {"sub": "google-ravi", "email": "Ravi@Example.com", "email_verified": True, "name": "Ravi K"}
    _fake_google(monkeypatch, claims)
    nonce, finish = _google_login(client)
    claims["nonce"] = nonce
    finish()
    me = client.get("/api/v1/auth/me").json()
    assert me["id"] == existing.user["id"] and me["sign_in"] == "google"


def test_google_rejects_unverified_email(client, monkeypatch):
    claims = {"sub": "g-x", "email": "x@example.com", "email_verified": False}
    _fake_google(monkeypatch, claims)
    nonce, finish = _google_login(client)
    claims["nonce"] = nonce
    assert finish().status_code == 401
