"""Shared fixtures for API tests.

API tests run against a real PostgreSQL database named by TEST_DATABASE_URL (it is wiped between
tests, so never point it at real data). Without TEST_DATABASE_URL, only the pure unit tests run.
"""
import os
import re
import uuid
from datetime import timedelta

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL")
if TEST_DB:
    # Must be set before the app (and its settings/engine) is imported.
    os.environ["DATABASE_URL"] = TEST_DB
    os.environ["SMTP_HOST"] = ""
    os.environ["FRONTEND_URL"] = "http://localhost:3000"
    os.environ["GOOGLE_CLIENT_ID"] = ""
    os.environ["GOOGLE_CLIENT_SECRET"] = ""

ORIGIN = {"Origin": "http://localhost:3000"}


def pytest_collection_modifyitems(config, items):
    if TEST_DB:
        return
    skip = pytest.mark.skip(reason="set TEST_DATABASE_URL to run API tests against PostgreSQL")
    for item in items:
        if "api" in item.keywords:
            item.add_marker(skip)


def pytest_configure(config):
    config.addinivalue_line("markers", "api: needs PostgreSQL (TEST_DATABASE_URL)")


@pytest.fixture(scope="session")
def app():
    from fastapi.testclient import TestClient
    from app.main import app as fastapi_app
    with TestClient(fastapi_app):  # runs startup: create tables + column top-ups
        yield fastapi_app


@pytest.fixture(autouse=True)
def clean_db(request):
    if "api" not in request.keywords:
        yield
        return
    request.getfixturevalue("app")
    from sqlalchemy import text
    from app.db import engine
    with engine.begin() as conn:
        conn.execute(text(
            "TRUNCATE assignments, draws, wishlist_items, invitations, party_members, parties, "
            "app_sessions, login_codes, users RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def emails(monkeypatch):
    """Captures every email the app tries to send: list of dicts {to, subject, text}."""
    sent = []
    from app import notify
    monkeypatch.setattr(notify, "send_email", lambda to, subject, text, html=None: sent.append(
        {"to": to, "subject": subject, "text": text}))
    return sent


@pytest.fixture
def client(app):
    """Anonymous client that sends the trusted browser Origin."""
    from fastapi.testclient import TestClient
    return TestClient(app, headers=ORIGIN)


@pytest.fixture
def make_user(app):
    """make_user("Asha") -> signed-in TestClient with .user (id, name, email). Bypasses Google."""
    from fastapi.testclient import TestClient
    from app.db import SessionLocal
    from app.models import AppSession, User, utcnow
    from app.security import COOKIE, digest, secret

    def factory(name="Test User", email=None, google=True):
        db = SessionLocal()
        try:
            email = email or f"{name.split()[0].lower()}.{uuid.uuid4().hex[:6]}@example.com"
            user = User(email=email, name=name, google_sub=f"g-{uuid.uuid4().hex}" if google else None)
            db.add(user)
            db.flush()
            raw = secret()
            db.add(AppSession(user_id=user.id, token_hash=digest(raw), expires_at=utcnow() + timedelta(days=1)))
            db.commit()
            c = TestClient(app, headers=ORIGIN)
            c.cookies.set(COOKIE, raw)
            c.user = {"id": str(user.id), "name": name, "email": email}
            return c
        finally:
            db.close()
    return factory


@pytest.fixture
def make_party():
    def factory(admin, **overrides):
        body = {"name": "Office Party", "event_date": "2030-12-24", "suggested_budget": 500,
                "currency": "INR", "max_wishes": 3, **overrides}
        response = admin.post("/api/v1/parties", json=body)
        assert response.status_code == 200, response.text
        return response.json()
    return factory


@pytest.fixture
def join():
    """join(admin, party, member, ...) -> members join via a fresh invite link."""
    def factory(admin, party, *members):
        link = admin.post(f"/api/v1/parties/{party['id']}/invitations").json()["invite_url"]
        token = link.rsplit("/", 1)[1]
        for member in members:
            response = member.post(f"/api/v1/invitations/{token}/join")
            assert response.status_code == 200, response.text
        return token
    return factory


def code_from(emails, to):
    """The 6-digit code from the newest login-code email sent to `to`."""
    for mail in reversed(emails):
        if mail["to"] == to and "is your MerryMatch code" in mail["subject"]:
            return re.search(r"\d{6}", mail["subject"]).group(0)
    raise AssertionError(f"no code email for {to}")
