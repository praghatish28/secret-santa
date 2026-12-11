import secrets

ALGORITHM_VERSION = "loop-v1"
_MAX_ATTEMPTS = 10_000


def generate_loop(member_ids, avoid=None):
    """Return {giver: receiver} forming ONE gift loop through everyone (A -> B -> C -> ... -> A).

    A single cycle means nobody gets themselves and there are no mutual pairs (A <-> B) once
    there are 3+ people. `avoid` is a previous {giver: receiver} mapping: when given, nobody keeps
    the same receiver as before (used for reshuffles; needs 3+ people).
    """
    ids = list(member_ids)
    if len(ids) < 2:
        raise ValueError("At least two participants are required")
    if len(set(ids)) != len(ids):
        raise ValueError("Participants must be unique")
    avoid = avoid or {}
    if avoid and len(ids) < 3:
        raise ValueError("A reshuffle needs at least three participants")
    rng = secrets.SystemRandom()
    for _ in range(_MAX_ATTEMPTS):
        order = ids.copy()
        rng.shuffle(order)
        mapping = {giver: order[(i + 1) % len(order)] for i, giver in enumerate(order)}
        if all(avoid.get(giver) != receiver for giver, receiver in mapping.items()):
            return mapping
    raise RuntimeError("Could not find a new draw that changes everyone's recipient")
