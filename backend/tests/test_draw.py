from app.draw import generate_derangement

def test_derangement_invariants():
    for n in range(2, 40):
        people = list(range(n))
        result = generate_derangement(people)
        assert set(result) == set(people)
        assert set(result.values()) == set(people)
        assert all(giver != receiver for giver, receiver in result.items())
