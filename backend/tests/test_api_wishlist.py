"""Module: wishlists."""
import pytest

pytestmark = pytest.mark.api


@pytest.fixture
def party_with_ben(make_user, make_party, join):
    asha, ben = make_user("Asha"), make_user("Ben")
    party = make_party(asha, max_wishes=2)
    join(asha, party, ben)
    return asha, ben, party


def wish_url(party):
    return f"/api/v1/parties/{party['id']}/wishlist"


def test_add_and_list_own_wishes(party_with_ben):
    asha, ben, party = party_with_ben
    created = ben.post(wish_url(party), json={"title": "Book", "estimated_price": 300, "priority": 5,
                                              "product_url": "https://shop.example/book", "description": "Hardcover"}).json()
    assert created["title"] == "Book" and created["estimated_price"] == 300.0 and created["priority"] == 5
    assert [w["title"] for w in ben.get(wish_url(party) + "/me").json()] == ["Book"]
    assert asha.get(wish_url(party) + "/me").json() == []  # others never see it before the draw


def test_wish_limit(party_with_ben):
    _, ben, party = party_with_ben
    for title in ("One", "Two"):
        assert ben.post(wish_url(party), json={"title": title}).status_code == 200
    response = ben.post(wish_url(party), json={"title": "Three"})
    assert response.status_code == 409 and "limit is 2" in response.json()["detail"]


@pytest.mark.parametrize("body", [
    {"title": ""}, {"title": "x" * 161}, {"title": "A", "priority": 6}, {"title": "A", "estimated_price": 0},
])
def test_wish_validation(party_with_ben, body):
    _, ben, party = party_with_ben
    assert ben.post(wish_url(party), json=body).status_code == 422


def test_product_url_must_be_http(party_with_ben):
    _, ben, party = party_with_ben
    assert ben.post(wish_url(party), json={"title": "A", "product_url": "javascript:alert(1)"}).status_code == 422


def test_budget_is_not_enforced(party_with_ben):
    _, ben, party = party_with_ben
    assert ben.post(wish_url(party), json={"title": "Pricey", "estimated_price": 99999}).status_code == 200


def test_update_and_delete_own_wish_only(party_with_ben):
    asha, ben, party = party_with_ben
    wish = ben.post(wish_url(party), json={"title": "Mug"}).json()
    assert ben.patch(f"/api/v1/wishlist/{wish['id']}", json={"title": "Big mug"}).json()["title"] == "Big mug"
    assert asha.patch(f"/api/v1/wishlist/{wish['id']}", json={"title": "Hacked"}).status_code == 403
    assert asha.delete(f"/api/v1/wishlist/{wish['id']}").status_code == 403
    assert ben.patch(f"/api/v1/wishlist/{wish['id']}", json={"bogus": 1}).status_code == 422
    assert ben.delete(f"/api/v1/wishlist/{wish['id']}").status_code == 200
    assert ben.get(wish_url(party) + "/me").json() == []


def test_outsider_cannot_add(party_with_ben, make_user):
    _, _, party = party_with_ben
    assert make_user("Outsider").post(wish_url(party), json={"title": "A"}).status_code == 404


def test_wishlist_locked_after_draw(party_with_ben):
    asha, ben, party = party_with_ben
    wish = ben.post(wish_url(party), json={"title": "Mug"}).json()
    asha.post(f"/api/v1/parties/{party['id']}/draw")
    assert ben.post(wish_url(party), json={"title": "Late"}).status_code == 409
    assert ben.patch(f"/api/v1/wishlist/{wish['id']}", json={"title": "x"}).status_code == 409
    assert ben.delete(f"/api/v1/wishlist/{wish['id']}").status_code == 409
