"""Module: passwordless email-code sign-up and login."""
import pytest

from conftest import code_from

pytestmark = pytest.mark.api
START, VERIFY = "/api/v1/auth/email/start", "/api/v1/auth/email/verify"


def signup(client, emails, email="zara@example.com", name="Zara Khan"):
    assert client.post(START, json={"email": email, "mode": "signup", "name": name}).status_code == 200
    return code_from(emails, email)


def test_signup_creates_account_and_signs_in(client, emails):
    code = signup(client, emails)
    response = client.post(VERIFY, json={"email": "zara@example.com", "code": code})
    assert response.status_code == 200 and "ss_session" in response.cookies
    me = client.get("/api/v1/auth/me").json()
    assert me["name"] == "Zara Khan" and me["sign_in"] == "email" and me["avatar_url"] is None


def test_signup_requires_name(client, emails):
    response = client.post(START, json={"email": "a@example.com", "mode": "signup"})
    assert response.status_code == 422 and emails == []


@pytest.mark.parametrize("email", ["not-an-email", "a@b", ""])
def test_invalid_email_rejected(client, email):
    assert client.post(START, json={"email": email, "mode": "login"}).status_code == 422


def test_login_unknown_email(client, emails):
    response = client.post(START, json={"email": "nobody@example.com", "mode": "login"})
    assert response.status_code == 404 and emails == []


def test_duplicate_signup_rejected_case_insensitive(client, emails, make_user):
    make_user("Zara", email="zara@example.com")
    response = client.post(START, json={"email": "ZARA@example.com", "mode": "signup", "name": "Zara"})
    assert response.status_code == 409


def test_login_flow_existing_user(client, emails, make_user):
    existing = make_user("Ishaan", email="ishaan@example.com")
    assert client.post(START, json={"email": "Ishaan@Example.com", "mode": "login"}).status_code == 200
    code = code_from(emails, "ishaan@example.com")
    assert client.post(VERIFY, json={"email": "ishaan@example.com", "code": code}).status_code == 200
    assert client.get("/api/v1/auth/me").json()["id"] == existing.user["id"]


def test_wrong_code_counts_attempts_then_locks(client, emails):
    code = signup(client, emails)
    wrong = "000000" if code != "000000" else "111111"
    for left in (4, 3, 2, 1):
        response = client.post(VERIFY, json={"email": "zara@example.com", "code": wrong})
        assert response.status_code == 400 and f"{left} tr" in response.json()["detail"]
    assert "Too many" in client.post(VERIFY, json={"email": "zara@example.com", "code": wrong}).json()["detail"]
    # Even the right code no longer works.
    assert client.post(VERIFY, json={"email": "zara@example.com", "code": code}).status_code == 400


def test_code_is_single_use(client, emails):
    code = signup(client, emails)
    assert client.post(VERIFY, json={"email": "zara@example.com", "code": code}).status_code == 200
    assert client.post(VERIFY, json={"email": "zara@example.com", "code": code}).status_code == 400


def test_new_code_replaces_old(client, emails):
    first = signup(client, emails)
    second = signup(client, emails)
    if first != second:
        assert client.post(VERIFY, json={"email": "zara@example.com", "code": first}).status_code == 400
    assert client.post(VERIFY, json={"email": "zara@example.com", "code": second}).status_code == 200


def test_expired_code_rejected(client, emails):
    from datetime import timedelta
    from app.db import SessionLocal
    from app.models import LoginCode, utcnow
    code = signup(client, emails)
    db = SessionLocal()
    db.query(LoginCode).update({"expires_at": utcnow() - timedelta(seconds=1)})
    db.commit(); db.close()
    assert client.post(VERIFY, json={"email": "zara@example.com", "code": code}).status_code == 400


def test_send_rate_limit(client, emails):
    statuses = [client.post(START, json={"email": "spam@example.com", "mode": "signup", "name": "Spam Test"}).status_code
                for _ in range(6)]
    assert statuses == [200] * 5 + [429]


def test_code_format_validated(client):
    assert client.post(VERIFY, json={"email": "zara@example.com", "code": "12ab56"}).status_code == 422


def test_email_auth_needs_trusted_origin(client):
    response = client.post(START, json={"email": "z@example.com", "mode": "login"}, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
