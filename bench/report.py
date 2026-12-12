"""The report (BENCH-07 AC-010): every metric by arm per feature, the verdicts, outcome counts and the judging summary.

Reads a run area's plan.json, runs.jsonl, scores.jsonl and judgments.jsonl (any may be missing: the report says so) and
its setups.jsonl when there is one (each setup's outcome is listed: a failed one was never cached),
writes results.json (every number the report shows) and report.md. The thresholds come from bench/thresholds.json,
named in the report by its path and git blob hash so a reader can tell which rules made the calls.
"""
import hashlib
import json
import os
import statistics

from bench import stats
from bench.runner import read_jsonl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
THRESHOLDS = os.path.join(HERE, "thresholds.json")
PRICES = os.path.join(HERE, "prices.json")
ARM_ORDER = ("previous", "candidate", "vanilla")
INPUTS = ("plan.json", "runs.jsonl", "scores.jsonl", "judgments.jsonl")
THRESHOLD_KEYS = ("cost_median_change", "wall_median_change", "bootstrap", "kappa_min", "sign_test_alpha")


class ReportError(ValueError):
    """The report can't be made (no run area, a broken thresholds file); the message says what."""


def blob_hash(data):
    """What `git hash-object` prints for these bytes, without git."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def load_thresholds(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
        values = json.loads(data.decode("utf-8"))
    except (OSError, ValueError) as e:
        raise ReportError(f"can't read the thresholds file {path}: {e}")
    missing = [k for k in THRESHOLD_KEYS if k not in values] if isinstance(values, dict) else list(THRESHOLD_KEYS)
    if missing:
        raise ReportError(f"thresholds file {path} has no {', '.join(missing)}")
    shown = os.path.relpath(path, ROOT) if os.path.abspath(path).startswith(ROOT + os.sep) else path
    return {"path": shown.replace(os.sep, "/"), "blob": blob_hash(data), "values": values}


def prices_as_of(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("as_of")
    except (OSError, ValueError, AttributeError):
        return None


def setup_row(r):
    """One setup line as the report shows it. `ok` is None for a line an older version wrote (no outcome recorded)."""
    return {"key": r.get("key"), "ref": r.get("ref"), "commit": r.get("commit"), "ok": r.get("ok"),
            "problem": r.get("problem"), "timed_out": r.get("timed_out"), "exit": r.get("exit"),
            "wall_s": r.get("wall_s"), "cost": r.get("cost"), "cost_source": r.get("cost_source")}


def _latest(rows):
    """The last record per id (a rerun line replaces the earlier one)."""
    by_id = {}
    for r in rows:
        by_id[r.get("id") or id(r)] = r
    return list(by_id.values())


def _median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def outcomes(runs):
    out = {"finished": 0, "stopped": {}, "failed": {}}
    for r in runs:
        kind = r.get("outcome")
        if kind == "finished":
            out["finished"] += 1
        elif kind in ("stopped", "failed"):
            why = r.get("outcome_detail") or "unknown"
            out[kind][why] = out[kind].get(why, 0) + 1
    return out


def cost_sources(runs):
    """How many runs' costs came from each source (transcripts, result, none); runs without the field aren't counted."""
    out = {}
    for r in runs:
        if r.get("cost_source"):
            out[r["cost_source"]] = out.get(r["cost_source"], 0) + 1
    return out


def arm_metrics(runs, scores):
    muts = stats.mutation_scores(scores)
    hidden = [s["hidden"] for s in scores if isinstance(s.get("hidden"), dict)
              and s["hidden"].get("total") is not None]
    existing = [s.get("existing_green") for s in scores if s.get("existing_green") is not None]
    return {
        "runs": len(runs), "scored": len(scores),
        "cost_sources": cost_sources(runs),
        "unpriced_models": sorted({m for r in runs for m in r.get("unpriced_models") or []}),
        "cost_median": _median(r.get("cost") for r in runs), "cost_mean": _mean(r.get("cost") for r in runs),
        "wall_median": _median(r.get("wall_s") for r in runs),
        "mutation_mean": _mean(muts), "mutation_na": sum(1 for m in muts if m is None),
        "hidden_passed": sum(int(h.get("passed") or 0) for h in hidden) if hidden else None,
        "hidden_total": sum(int(h["total"]) for h in hidden) if hidden else None,
        "existing_green": sum(1 for g in existing if g) if existing else None,
        "existing_checked": len(existing),
        "lines_outside_mean": _mean(s.get("lines_outside_request") for s in scores),
        "outcomes": outcomes(runs),
    }


def judging(rows, thresholds):
    """judge.summarise's numbers with the call made against the thresholds file's kappa_min and sign_test_alpha."""
    from bench import judge
    s = judge.summarise(rows)
    kmin, alpha = thresholds["kappa_min"], thresholds["sign_test_alpha"]
    ok = s["kappa"] is not None and s["kappa"] >= kmin and s["sign_test_p"] is not None and s["sign_test_p"] < alpha
    s["call"] = s["call"] if ok else "no call"
    s["kappa_min"], s["sign_test_alpha"] = kmin, alpha
    return s


def build(out, seed=0, thresholds_path=THRESHOLDS, prices_path=PRICES):
    """results.json's content for the run area `out`."""
    if not os.path.isdir(out):
        raise ReportError(f"no run area at {out}")
    th = load_thresholds(thresholds_path)
    missing = [n for n in INPUTS if not os.path.isfile(os.path.join(out, n))]
    plan = {}
    if "plan.json" not in missing:
        try:
            with open(os.path.join(out, "plan.json"), encoding="utf-8") as f:
                plan = json.load(f)
        except ValueError as e:
            raise ReportError(f"plan.json in {out} is not JSON: {e}")
    runs = _latest(read_jsonl(os.path.join(out, "runs.jsonl")))
    scores = _latest(read_jsonl(os.path.join(out, "scores.jsonl")))
    judgments = read_jsonl(os.path.join(out, "judgments.jsonl"))
    setups = [setup_row(r) for r in read_jsonl(os.path.join(out, "setups.jsonl"))]
    refs = {"previous": plan.get("previous"), "candidate": plan.get("candidate"), "vanilla": None}
    commits = plan.get("commits") if isinstance(plan.get("commits"), dict) else {}
    for r in runs:
        if r.get("arm") in ("previous", "candidate") and not refs[r["arm"]]:
            refs[r["arm"]] = r.get("ref")
    names = sorted({r.get("feature") for r in runs + scores + list(plan.get("runs") or []) if r.get("feature")})
    features = {}
    for name in names:
        fr = [r for r in runs if r.get("feature") == name]
        fs = [s for s in scores if s.get("feature") == name]
        arms = {}
        for arm in ARM_ORDER + tuple(sorted({r.get("arm") for r in fr + fs if r.get("arm") not in ARM_ORDER})):
            ar, ascore = [r for r in fr if r.get("arm") == arm], [s for s in fs if s.get("arm") == arm]
            if ar or ascore or arm in ARM_ORDER:
                arms[arm] = arm_metrics(ar, ascore)
        side = {arm: ([r for r in fr if r.get("arm") == arm], [s for s in fs if s.get("arm") == arm])
                for arm in ("previous", "candidate")}
        verdicts = stats.compare(side["previous"][0], side["candidate"][0], side["previous"][1],
                                 side["candidate"][1], th["values"], seed=seed)
        features[name] = {"arms": arms, "verdicts": verdicts}
    return {"thresholds": th, "prices_as_of": prices_as_of(prices_path), "seed": seed, "missing": missing,
            "tier": plan.get("tier"), "refs": refs, "commits": commits, "setups": setups, "features": features,
            "judging": judging(judgments, th["values"]) if "judgments.jsonl" not in missing else None}


def _num(x, fmt="{:.4f}"):
    return "–" if x is None else fmt.format(x)


def _counts(d):
    return ", ".join(f"{k} {v}" for k, v in sorted(d.items())) or "0"


def _reason(v):
    return f"; no call because {v['reason']}" if v.get("reason") and v["verdict"] == "no call" else ""


def _verdict_line(label, v, unit):
    if v["change"] is None:
        why = f"{v['n_previous']} vs {v['n_candidate']} runs"
        if v["previous_median"] is not None:
            why += f", previous median {_num(v['previous_median'], unit)}"
        return f"- {label}: {v['verdict']} ({why}){_reason(v)}"
    return (f"- {label}: {v['verdict']} (median {_num(v['previous_median'], unit)} → "
            f"{_num(v['candidate_median'], unit)}, {v['change'] * 100:+.1f}%; "
            f"{v['n_previous']} vs {v['n_candidate']} runs){_reason(v)}")


def render(res):
    th = res["thresholds"]
    tv = th["values"]
    lines = ["# Benchmark report", ""]
    lines.append(f"- Thresholds: `{th['path']}` blob `{th['blob']}`: cost and wall time "
                 f"±{tv['cost_median_change'] * 100:g}% / ±{tv['wall_median_change'] * 100:g}% median change; "
                 f"mutation score a {tv['bootstrap']['confidence'] * 100:g}% bootstrap interval "
                 f"({tv['bootstrap']['resamples']} resamples, seed {res['seed']}) that must exclude 0; judging "
                 f"κ ≥ {tv['kappa_min']}, sign test p < {tv['sign_test_alpha']}.")
    lines.append(f"- Prices: `bench/prices.json` as of {res['prices_as_of'] or 'unknown'}.")
    refs = res["refs"]
    commits = res.get("commits") or {}

    def named(arm):
        sha = commits.get(arm)
        return f"{refs.get(arm) or '?'}{' (commit ' + sha[:10] + ')' if sha else ''}"
    lines.append(f"- Previous {named('previous')}, candidate {named('candidate')}"
                 f"{', tier ' + res['tier'] if res.get('tier') else ''}.")
    for name in res["missing"]:
        lines.append(f"- no {name} in the run area")
    lines.append("")
    if res.get("setups"):
        lines += ["## Setups", "", "One headless `/sdlc:setup` per sdlc version and repo; a failed one is never cached, "
                  "so its runs were not made from it.", "",
                  "| setup | ref | outcome | wall s | cost $ |", "|---|---|---|---|---|"]
        for st in res["setups"]:
            sha = f" ({st['commit'][:10]})" if st.get("commit") else ""
            outcome = "unknown (not recorded)" if st["ok"] is None else \
                "ok" if st["ok"] else f"failed: {st['problem'] or 'unknown'}"
            lines.append(f"| {st['key']} | {st['ref'] or '?'}{sha} | {outcome} | {_num(st['wall_s'], '{:.1f}')} | "
                         f"{_num(st['cost'])} |")
        lines.append("")
    if not res["features"]:
        lines += ["No runs to report.", ""]
    for name, f in res["features"].items():
        lines += [f"## {name}", "",
                  "| arm | runs | cost median $ | cost mean $ | wall median s | mutation mean | mutation n/a | "
                  "hidden passed | existing green | lines outside request (mean) | finished | stopped | failed | "
                  "cost source |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for arm, m in f["arms"].items():
            label = f"{arm} ({refs[arm]})" if refs.get(arm) else arm
            hidden = "–" if m["hidden_total"] is None else f"{m['hidden_passed']}/{m['hidden_total']}"
            green = "–" if m["existing_green"] is None else f"{m['existing_green']}/{m['existing_checked']}"
            o = m["outcomes"]
            lines.append(f"| {label} | {m['runs']} | {_num(m['cost_median'])} | {_num(m['cost_mean'])} | "
                         f"{_num(m['wall_median'], '{:.1f}')} | {_num(m['mutation_mean'], '{:.3f}')} | "
                         f"{m['mutation_na']} | {hidden} | {green} | {_num(m['lines_outside_mean'], '{:.1f}')} | "
                         f"{o['finished']} | {_counts(o['stopped'])} | {_counts(o['failed'])} | "
                         f"{_counts(m['cost_sources']) if m['cost_sources'] else '–'} |")
        unpriced = {arm: m["unpriced_models"] for arm, m in f["arms"].items() if m["unpriced_models"]}
        for arm, models in unpriced.items():
            lines.append(f"\nUnpriced models in {arm} (priced at $0 in its costs): {', '.join(models)}")
        v = f["verdicts"]
        mv = v["mutation"]
        lines += ["", "Candidate against previous:", _verdict_line("cost", v["cost"], "${:.4f}"),
                  _verdict_line("wall time", v["wall"], "{:.1f}s")]
        if mv["difference"] is None:
            mline = f"{mv['n_previous']} vs {mv['n_candidate']} scored runs"
        else:
            mline = (f"difference {mv['difference']:+.3f}, {mv['confidence'] * 100:g}% interval "
                     f"[{mv['low']:+.3f}, {mv['high']:+.3f}]; {mv['n_previous']} vs {mv['n_candidate']} runs")
        lines += [f"- mutation score: {mv['verdict']} ({mline}; n/a left out: previous {mv['na_previous']}, "
                  f"candidate {mv['na_candidate']})", ""]
    j = res["judging"]
    lines += ["## Judging", ""]
    if j is None:
        lines.append("No judgments.jsonl: not judged (release tier, or `bench.py judge` not run).")
    else:
        wins = "; ".join(f"{k} {w['candidate_wins']}-{w['previous_wins']}" for k, w in j["per_judge"].items())
        kappa = "n/a" if j["kappa"] is None else f"{j['kappa']:.2f}"
        p = "n/a" if j["sign_test_p"] is None else f"{j['sign_test_p']:.3f}"
        lines.append(f"- {j['pairs']} pairs judged, {j['skipped']} skipped; candidate-previous wins: "
                     f"{wins or 'none'}; κ {kappa} (min {j['kappa_min']}), sign test p {p}")
        lines.append(f"- judged quality: {j['call']}")
    lines.append("")
    return "\n".join(lines)


def write(out, seed=0, thresholds_path=THRESHOLDS, prices_path=PRICES):
    """Build the results, write results.json and report.md in `out`; returns the results."""
    res = build(out, seed, thresholds_path, prices_path)
    with open(os.path.join(out, "results.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, sort_keys=True, ensure_ascii=False)
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as f:
        f.write(render(res))
    return res
