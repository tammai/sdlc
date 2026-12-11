"""The run schedule: arms, tiers and interleaved rounds, with a cost estimate."""
import random
import re

ARMS = ("previous", "candidate", "vanilla")
TIERS = {"release": {"runs": 3, "judging": False}, "full": {"runs": 5, "judging": True}}


def arm_kind(arm):
    return "vanilla" if arm == "vanilla" else "sdlc"


def safe(text):
    """A ref or name as a folder-safe word."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", text)


def plan(features, previous, candidate, tier="release", runs=None, seed=0):
    """Rounds 1..n; each holds every feature x arm once, in an order shuffled by (seed, round)."""
    if tier not in TIERS:
        raise ValueError(f"unknown tier {tier!r}: {', '.join(TIERS)}")
    n = TIERS[tier]["runs"] if runs is None else runs
    refs = {"previous": previous, "candidate": candidate, "vanilla": None}
    out = []
    for rnd in range(1, n + 1):
        cells = [(f, a) for f in features for a in ARMS]
        random.Random(seed * 1000 + rnd).shuffle(cells)
        for f, a in cells:
            out.append({"id": f"{f['name']}.{a}.r{rnd}", "feature": f["name"], "arm": a, "ref": refs[a],
                        "round": rnd, "estimate_usd": f["estimate_usd"][arm_kind(a)]})
    return {"tier": tier, "seed": seed, "previous": previous, "candidate": candidate,
            "judging": TIERS[tier]["judging"], "runs": out,
            "estimate_usd": round(sum(r["estimate_usd"] for r in out), 6)}
