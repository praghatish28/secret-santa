import secrets

def generate_derangement(member_ids):
    ids = list(member_ids)
    if len(ids) < 2:
        raise ValueError("At least two participants are required")
    receivers = ids.copy()
    rng = secrets.SystemRandom()
    while True:
        rng.shuffle(receivers)
        if all(giver != receiver for giver, receiver in zip(ids, receivers)):
            return dict(zip(ids, receivers))
