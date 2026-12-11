"""Verdicts for the candidate against the previous release (BENCH-07 AC-008). Pure functions, no I/O.

Cost and wall time: by the median change, `better` when the candidate's median is lower by at least the threshold,
`worse` when higher by at least it. Mutation score: by the difference of means (candidate - previous) with a seeded
percentile bootstrap interval, a call only when the interval excludes 0. Fewer than 2 values a side: `no call`.
"""
import random
import statistics

MIN_RUNS = 2


def _values(xs):
    return [float(x) for x in xs if x is not None]


def median_verdict(previous, candidate, threshold):
    """{verdict, previous_median, candidate_median, change, n_previous, n_candidate}; lower is better.
    change is (candidate - previous) / previous, None when either side is short or the previous median is 0."""
    prev, cand = _values(previous), _values(candidate)
    out = {"verdict": "no call", "previous_median": None, "candidate_median": None, "change": None,
           "n_previous": len(prev), "n_candidate": len(cand)}
    if len(prev) < MIN_RUNS or len(cand) < MIN_RUNS:
        return out
    pm, cm = statistics.median(prev), statistics.median(cand)
    out.update(previous_median=pm, candidate_median=cm)
    if pm <= 0:
        return out
    change = (cm - pm) / pm
    out["change"] = change
    rounded = round(change, 9)  # 1.15 / 1.0 - 1 is 0.1499999…: exactly the threshold is a call
    if rounded <= -threshold:
        out["verdict"] = "better"
    elif rounded >= threshold:
        out["verdict"] = "worse"
    return out


def bootstrap_interval(previous, candidate, seed, resamples, confidence):
    """Percentile interval of mean(candidate) - mean(previous), resampling each side with replacement."""
    rng = random.Random(seed)
    diffs = []
    for _ in range(resamples):
        c = [rng.choice(candidate) for _ in candidate]
        p = [rng.choice(previous) for _ in previous]
        diffs.append(sum(c) / len(c) - sum(p) / len(p))
    diffs.sort()
    tail = (1 - confidence) / 2
    lo = min(len(diffs) - 1, max(0, int(tail * resamples)))
    hi = min(len(diffs) - 1, max(0, int(round((1 - tail) * resamples)) - 1))
    return diffs[lo], diffs[hi]


def mean_verdict(previous, candidate, seed, resamples, confidence):
    """{verdict, difference, low, high, n_previous, n_candidate, na_previous, na_candidate}; higher is better.
    None values are the runs scored n/a: left out and counted."""
    prev, cand = _values(previous), _values(candidate)
    out = {"verdict": "no call", "difference": None, "low": None, "high": None, "n_previous": len(prev),
           "n_candidate": len(cand), "na_previous": len(previous) - len(prev),
           "na_candidate": len(candidate) - len(cand), "confidence": confidence, "resamples": resamples,
           "seed": seed}
    if len(prev) < MIN_RUNS or len(cand) < MIN_RUNS:
        return out
    out["difference"] = sum(cand) / len(cand) - sum(prev) / len(prev)
    out["low"], out["high"] = bootstrap_interval(prev, cand, seed, resamples, confidence)
    if out["low"] > 0:
        out["verdict"] = "better"
    elif out["high"] < 0:
        out["verdict"] = "worse"
    return out


def mutation_scores(scores):
    """Each score record's mutation score, None when it was n/a."""
    return [(s.get("mutation") or {}).get("score") for s in scores]


def compare(prev_runs, cand_runs, prev_scores, cand_scores, thresholds, seed=0):
    """{cost, wall, mutation}: the three verdicts for one feature, from its runs.jsonl and scores.jsonl records."""
    boot = thresholds["bootstrap"]
    return {
        "cost": median_verdict([r.get("cost") for r in prev_runs], [r.get("cost") for r in cand_runs],
                               thresholds["cost_median_change"]),
        "wall": median_verdict([r.get("wall_s") for r in prev_runs], [r.get("wall_s") for r in cand_runs],
                               thresholds["wall_median_change"]),
        "mutation": mean_verdict(mutation_scores(prev_scores), mutation_scores(cand_scores), seed,
                                 int(boot["resamples"]), float(boot["confidence"])),
    }
