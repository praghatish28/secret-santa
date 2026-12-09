from app.security import digest, secret

def test_tokens_are_random_and_hashes_are_stable():
    first, second = secret(), secret()
    assert first != second and len(first) > 30
    assert digest(first) != first
    assert digest(first) == digest(first)
