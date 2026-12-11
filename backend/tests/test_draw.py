import pytest

from app.draw import generate_loop


def is_single_loop(mapping):
    start = next(iter(mapping))
    seen, current = set(), start
    while current not in seen:
        seen.add(current)
        current = mapping[current]
    return current == start and len(seen) == len(mapping)


def test_loop_invariants():
    for n in range(2, 40):
        people = list(range(n))
        result = generate_loop(people)
        assert set(result) == set(people)
        assert set(result.values()) == set(people)
        assert all(giver != receiver for giver, receiver in result.items())
        assert is_single_loop(result)


def test_no_mutual_pairs_with_three_or_more():
    for n in range(3, 12):
        for _ in range(50):
            result = generate_loop(range(n))
            assert all(result[result[giver]] != giver for giver in result)


def test_reshuffle_changes_everyones_recipient():
    for n in range(3, 25):
        people = list(range(n))
        previous = generate_loop(people)
        for _ in range(20):
            new = generate_loop(people, avoid=previous)
            assert is_single_loop(new)
            assert all(new[giver] != previous[giver] for giver in people)


def test_reshuffle_needs_three_people():
    with pytest.raises(ValueError):
        generate_loop([1, 2], avoid={1: 2, 2: 1})


def test_rejects_too_few_or_duplicates():
    with pytest.raises(ValueError):
        generate_loop([1])
    with pytest.raises(ValueError):
        generate_loop([1, 1, 2])
