"""Module: draw, reveal, reshuffle, reopen and their emails."""
import pytest

pytestmark = pytest.mark.api


@pytest.fixture
def group(make_user, make_party, join):
    def factory(n):
        names = ["Asha", "Ben", "Cara", "Dev", "Esha", "Farid"][:n]
        people = [make_user(name) for name in names]
        party = make_party(people[0])
        if n > 1:
            join(people[0], party, *people[1:])
        return people, party
    return factory


def url(party, path=""):
    return f"/api/v1/parties/{party['id']}{path}"


def assignments(people, party):
    return {p.user["name"]: p.get(url(party, "/assignments/me")).json()["recipient"]["name"] for p in people}


def assert_single_loop(mapping):
    start = next(iter(mapping)); seen, current = set(), start
    while current not in seen:
        seen.add(current); current = mapping[current]
    assert current == start and len(seen) == len(mapping)


def test_draw_needs_two_people(group):
    (asha,), party = group(1)
    response = asha.post(url(party, "/draw"))
    assert response.status_code == 409 and "two" in response.json()["detail"]


def test_only_admin_can_draw(group):
    (asha, ben, cara), party = group(3)
    assert ben.post(url(party, "/draw")).status_code == 403


@pytest.mark.parametrize("n", [2, 3, 5, 6])
def test_draw_makes_one_loop_and_emails_everyone(group, emails, n):
    people, party = group(n)
    emails.clear()
    assert people[0].post(url(party, "/draw")).json()["status"] == "DRAWN"
    mapping = assignments(people, party)
    assert all(giver != receiver for giver, receiver in mapping.items())
    assert_single_loop(mapping)
    draw_mails = [m for m in emails if "draw for Office Party is done" in m["subject"]]
    assert sorted(m["to"] for m in draw_mails) == sorted(p.user["email"] for p in people)
    assert all(name not in m["text"] for m in draw_mails for name in ("recipient",))  # match never emailed


def test_cannot_draw_twice(group):
    (asha, ben), party = group(2)
    asha.post(url(party, "/draw"))
    assert asha.post(url(party, "/draw")).status_code == 409


def test_assignment_hidden_before_draw_and_for_outsiders(group, make_user):
    (asha, ben), party = group(2)
    assert ben.get(url(party, "/assignments/me")).status_code == 404
    asha.post(url(party, "/draw"))
    assert make_user("Outsider").get(url(party, "/assignments/me")).status_code == 404


def test_recipient_wishlist_visible_only_to_their_santa(group):
    (asha, ben, cara), party = group(3)
    for person, title in ((asha, "Asha gift"), (ben, "Ben gift"), (cara, "Cara gift")):
        person.post(url(party, "/wishlist"), json={"title": title})
    asha.post(url(party, "/draw"))
    for person in (asha, ben, cara):
        recipient = person.get(url(party, "/assignments/me")).json()["recipient"]["name"]
        titles = [w["title"] for w in person.get(url(party, "/assignments/me/wishlist")).json()]
        assert titles == [f"{recipient} gift"]


def test_reveal_tracking_shown_to_admin_only(group):
    (asha, ben, cara), party = group(3)
    asha.post(url(party, "/draw"))
    assert asha.get(url(party)).json()["revealed_count"] == 0
    ben.get(url(party, "/assignments/me")); ben.get(url(party, "/assignments/me"))  # counted once
    cara.get(url(party, "/assignments/me"))
    assert asha.get(url(party)).json()["revealed_count"] == 2
    assert "revealed_count" not in ben.get(url(party)).json()


def test_reshuffle_changes_everyones_recipient(group, emails):
    people, party = group(4)
    admin = people[0]
    admin.post(url(party, "/draw"))
    before = assignments(people, party)
    emails.clear()
    response = admin.post(url(party, "/reshuffle"))
    assert response.status_code == 200 and response.json()["reshuffle_count"] == 1
    after = assignments(people, party)
    assert_single_loop(after)
    assert all(before[name] != after[name] for name in before)
    assert people[1].get(url(party)).json()["reshuffle_count"] == 1  # visible to members
    reshuffle_mails = [m for m in emails if "was reshuffled" in m["subject"]]
    assert sorted(m["to"] for m in reshuffle_mails) == sorted(p.user["email"] for p in people)


def test_reshuffle_resets_reveals(group):
    (asha, ben, cara), party = group(3)
    asha.post(url(party, "/draw"))
    ben.get(url(party, "/assignments/me"))
    asha.post(url(party, "/reshuffle"))
    assert asha.get(url(party)).json()["revealed_count"] == 0


def test_reshuffle_rules(group):
    (asha, ben), party = group(2)
    assert asha.post(url(party, "/reshuffle")).status_code == 409  # nothing drawn yet
    asha.post(url(party, "/draw"))
    response = asha.post(url(party, "/reshuffle"))
    assert response.status_code == 409 and "three" in response.json()["detail"]


def test_only_admin_can_reshuffle_or_reopen(group):
    (asha, ben, cara), party = group(3)
    asha.post(url(party, "/draw"))
    assert ben.post(url(party, "/reshuffle")).status_code == 403
    assert ben.post(url(party, "/reopen")).status_code == 403


def test_reopen_cancels_draw_and_allows_redraw(group, make_user, emails):
    (asha, ben, cara), party = group(3)
    asha.post(url(party, "/draw"))
    emails.clear()
    assert asha.post(url(party, "/reopen")).json()["status"] == "OPEN"
    assert asha.get(url(party)).json()["status"] == "OPEN"
    assert ben.get(url(party, "/assignments/me")).status_code == 404
    assert len([m for m in emails if "was cancelled" in m["subject"]]) == 3
    # Party is open again: wishlists unlock and new people can join.
    assert ben.post(url(party, "/wishlist"), json={"title": "New idea"}).status_code == 200
    dev = make_user("Dev")
    token = asha.post(url(party, "/invitations")).json()["invite_url"].rsplit("/", 1)[1]
    assert dev.post(f"/api/v1/invitations/{token}/join").status_code == 200
    assert asha.post(url(party, "/draw")).status_code == 200
    assert asha.get(url(party)).json()["member_count"] == 4


def test_reopen_requires_drawn_party(group):
    (asha, ben), party = group(2)
    assert asha.post(url(party, "/reopen")).status_code == 409


def test_draw_actions_need_trusted_origin(group):
    (asha, ben, cara), party = group(3)
    evil = {"Origin": "https://evil.example"}
    assert asha.post(url(party, "/draw"), headers=evil).status_code == 403
