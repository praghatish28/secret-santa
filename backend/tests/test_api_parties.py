"""Module: parties and invitations."""
import pytest

pytestmark = pytest.mark.api


def test_create_party_makes_creator_admin(make_user, make_party):
    asha = make_user("Asha")
    party = make_party(asha, name="Family Xmas")
    assert party["status"] == "OPEN" and party["member_count"] == 1 and party["reshuffle_count"] == 0
    detail = asha.get(f"/api/v1/parties/{party['id']}").json()
    assert detail["my_role"] == "ADMIN"
    assert [p["name"] for p in asha.get("/api/v1/parties").json()] == ["Family Xmas"]


@pytest.mark.parametrize("override", [
    {"name": "x"}, {"suggested_budget": 0}, {"currency": "rupees"}, {"max_wishes": 0}, {"max_wishes": 21},
    {"max_members": 1}, {"event_date": "not-a-date"},
])
def test_create_party_validation(make_user, override):
    body = {"name": "Party", "event_date": "2030-12-24", "suggested_budget": 100, **override}
    assert make_user().post("/api/v1/parties", json=body).status_code == 422


def test_party_needs_sign_in(client):
    assert client.get("/api/v1/parties").status_code == 401


def test_non_member_cannot_see_party(make_user, make_party):
    party = make_party(make_user("Asha"))
    outsider = make_user("Outsider")
    assert outsider.get(f"/api/v1/parties/{party['id']}").status_code == 404
    assert outsider.get(f"/api/v1/parties/{party['id']}/members").status_code == 404


def test_invite_and_join(make_user, make_party, emails):
    asha, ben = make_user("Asha"), make_user("Ben")
    party = make_party(asha)
    invite = asha.post(f"/api/v1/parties/{party['id']}/invitations").json()
    assert invite["invite_url"].startswith("http://localhost:3000/join/")
    token = invite["invite_url"].rsplit("/", 1)[1]
    info = ben.get(f"/api/v1/invitations/{token}").json()
    assert info["party_name"] == "Office Party" and info["currency"] == "INR"
    assert ben.post(f"/api/v1/invitations/{token}/join").json() == {"party_id": party["id"], "already_member": False}
    assert ben.post(f"/api/v1/invitations/{token}/join").json()["already_member"] is True
    members = asha.get(f"/api/v1/parties/{party['id']}/members").json()
    assert sorted((m["name"], m["role"]) for m in members) == [("Asha", "ADMIN"), ("Ben", "MEMBER")]
    # The admin is emailed exactly once, when Ben first joins.
    joined = [m for m in emails if "joined" in m["subject"]]
    assert len(joined) == 1 and joined[0]["to"] == asha.user["email"] and "Ben joined Office Party" in joined[0]["subject"]


def test_only_admin_can_invite(make_user, make_party, join):
    asha, ben = make_user("Asha"), make_user("Ben")
    party = make_party(asha)
    join(asha, party, ben)
    assert ben.post(f"/api/v1/parties/{party['id']}/invitations").status_code == 403


def test_invalid_and_expired_invites(make_user, make_party, client):
    from datetime import timedelta
    from app.db import SessionLocal
    from app.models import Invitation, utcnow
    asha = make_user("Asha")
    party = make_party(asha)
    assert client.get("/api/v1/invitations/nope").status_code == 404
    token = asha.post(f"/api/v1/parties/{party['id']}/invitations").json()["invite_url"].rsplit("/", 1)[1]
    db = SessionLocal(); db.query(Invitation).update({"expires_at": utcnow() - timedelta(minutes=1)}); db.commit(); db.close()
    assert client.get(f"/api/v1/invitations/{token}").status_code == 404
    assert make_user("Late").post(f"/api/v1/invitations/{token}/join").status_code == 404


def test_party_full(make_user, make_party, join):
    asha = make_user("Asha")
    party = make_party(asha, max_members=2)
    token = join(asha, party, make_user("Ben"))
    assert make_user("Cara").post(f"/api/v1/invitations/{token}/join").status_code == 409


def test_cannot_join_after_draw(make_user, make_party, join):
    asha = make_user("Asha")
    party = make_party(asha)
    token = join(asha, party, make_user("Ben"))
    asha.post(f"/api/v1/parties/{party['id']}/draw")
    assert make_user("Cara").post(f"/api/v1/invitations/{token}/join").status_code == 409
    assert asha.post(f"/api/v1/parties/{party['id']}/invitations").status_code == 409


def test_join_needs_sign_in_and_origin(make_user, make_party, client):
    asha = make_user("Asha")
    party = make_party(asha)
    token = asha.post(f"/api/v1/parties/{party['id']}/invitations").json()["invite_url"].rsplit("/", 1)[1]
    assert client.post(f"/api/v1/invitations/{token}/join").status_code == 401
    ben = make_user("Ben")
    assert ben.post(f"/api/v1/invitations/{token}/join", headers={"Origin": "https://evil.example"}).status_code == 403
