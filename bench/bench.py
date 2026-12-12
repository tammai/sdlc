"""sdlc's benchmark: previous release, candidate and vanilla Claude Code on fixed features (BENCH-07).

    python3 bench/bench.py plan --previous sdlc--v3.29.1 --candidate HEAD [--tier release|full] [--json]
    python3 bench/bench.py run  --previous sdlc--v3.29.1 --candidate HEAD --out <dir> --yes [--max-cost 20]
    python3 bench/bench.py score --out <dir> [--jobs 2]
    python3 bench/bench.py judge --out <dir> --yes            # full tier: pairwise judging
    python3 bench/bench.py report --out <dir>
    python3 bench/bench.py check-features [--features sum,hmac]

A real run spends money: `run` prints the estimate and starts nothing without --yes. See bench/README.md.
"""
import argparse
import json
import os
import signal
import sys
import tempfile

# This file's folder would shadow the `bench` package on sys.path: put the repo root there instead.
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if sys.path and os.path.abspath(sys.path[0] or ".") == HERE:
    sys.path[0] = ROOT
elif ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from bench import features as features_mod  # noqa: E402
from bench import procs, schedule  # noqa: E402
from bench.runner import Runner, RunError, plugin_warning, resolve_commit  # noqa: E402


def say(*parts):
    print(*parts, flush=True)


def common(p):
    p.add_argument("--previous", required=True, help="git ref of the previous release (e.g. sdlc--v3.29.1)")
    p.add_argument("--candidate", required=True, help="git ref of the candidate (e.g. HEAD or a branch)")
    p.add_argument("--tier", default="release", choices=sorted(schedule.TIERS))
    p.add_argument("--runs", type=int, help="runs per feature x arm (default: the tier's)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--features-dir", help="where the features are (default bench/features)")
    p.add_argument("--features", help="comma-separated feature names (default: all)")
    p.add_argument("--plugin-repo", default=ROOT, help="git repo the refs are read from (default this checkout)")


def build_plan(args):
    only = [n.strip() for n in args.features.split(",") if n.strip()] if args.features else None
    feats = features_mod.load(args.features_dir, only)
    return feats, schedule.plan(feats, args.previous, args.candidate, args.tier, args.runs, args.seed)


def pin_commits(args, plan):
    """Resolve the plan's two refs to commits once, now, and store them in the plan and in each of its runs."""
    commits = {"previous": resolve_commit(args.plugin_repo, args.previous),
               "candidate": resolve_commit(args.plugin_repo, args.candidate)}
    plan["commits"] = commits
    for r in plan["runs"]:
        r["commit"] = commits.get(r["arm"])
    return plan


def check_area_plan(out, plan):
    """Refuse to resume into a run area whose plan was made for other commits: its records aren't this plan's."""
    path = os.path.join(out, "plan.json")
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f).get("commits")
    except (OSError, ValueError, AttributeError):
        return
    if isinstance(old, dict) and old != plan["commits"]:
        def short(c):
            return ", ".join(f"{k} {str(v)[:10]}" for k, v in sorted(c.items()))
        raise RunError(f"{out} holds a plan for other commits ({short(old)}); this plan is {short(plan['commits'])}. "
                       f"Use another --out (or delete this run area) so the records and exports match the commits")


def warn_user_plugin():
    line = plugin_warning()
    if line:
        print(line, file=sys.stderr, flush=True)


def cmd_plan(args):
    _, plan = build_plan(args)
    if args.json:
        print(json.dumps(plan, indent=1))
        return 0
    say(f"{len(plan['runs'])} runs, tier {plan['tier']}, seed {plan['seed']}, judging "
        f"{'on' if plan['judging'] else 'off'}; estimate ${plan['estimate_usd']:.2f} (sdlc setups extra)")
    for r in plan["runs"]:
        say(f"  round {r['round']}  {r['id']}")
    return 0


def cmd_run(args):
    feats, plan = build_plan(args)
    pin_commits(args, plan)
    warn_user_plugin()
    if not args.yes:
        say(f"estimate: ${plan['estimate_usd']:.2f} for {len(plan['runs'])} runs (plus one /sdlc:setup per "
            f"version and repo). Nothing started: pass --yes to run it.")
        return 2
    out = args.out or os.path.join(tempfile.gettempdir(), "sdlc-bench",
                                   f"{schedule.safe(args.previous)}-vs-{schedule.safe(args.candidate)}")
    os.makedirs(out, exist_ok=True)
    check_area_plan(out, plan)
    with open(os.path.join(out, "plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=1)
    say(f"run area: {out}")
    runner = Runner(feats, out, args.plugin_repo, claude=args.claude, model=args.model, timeout=args.timeout,
                    jobs=args.jobs, max_cost=args.max_cost, log=say)
    recs = runner.run(plan)
    say(f"{len(recs)} runs recorded in {os.path.join(out, 'runs.jsonl')}; spent ${runner.spent():.2f}")
    return 0


def cmd_score(args):
    from bench import metrics
    out = os.path.abspath(args.out)
    if not os.path.isfile(os.path.join(out, "runs.jsonl")):
        print(f"bench: no runs.jsonl in {out}: run `bench.py run --out {args.out}` first", file=sys.stderr)
        return 2
    names = sorted({r.get("feature") for r in metrics.read_jsonl(os.path.join(out, "runs.jsonl")) if r.get("feature")})
    feats = features_mod.load(args.features_dir)
    errors = metrics.score_all(out, [f for f in feats if f["name"] in names], jobs=args.jobs, timeout=args.timeout,
                               log=say)
    for e in errors:
        print(f"bench: {e}", file=sys.stderr)
    say(f"scores in {os.path.join(out, 'scores.jsonl')}")
    return 2 if errors else 0


# --- judge (B4): pairwise judging of candidate against previous, AC-009 ---
def cmd_judge(args):
    from bench import judge
    judges = [j.strip() for j in args.judges.split(",") if j.strip()]
    if not judges:
        raise ValueError("--judges names no model")
    warn_user_plugin()
    out = os.path.abspath(args.out)
    todo, _ = judge.pairs(judge.read_jsonl(os.path.join(out, "runs.jsonl")))
    names = sorted({p["feature"] for p in todo})
    requests = {f["name"]: f["request"] for f in features_mod.load(args.features_dir, names)} if names else {}
    pending = judge.judge_area(out, requests, judges, seed=args.seed, claude=args.claude, yes=args.yes,
                               jobs=args.jobs, timeout=args.timeout, log=say)
    if not args.yes:
        return 2
    s = judge.summarise(judge.read_jsonl(os.path.join(out, "judgments.jsonl")))
    wins = "; ".join(f"{j} {w['candidate_wins']}-{w['previous_wins']}" for j, w in s["per_judge"].items())
    kappa = "n/a" if s["kappa"] is None else f"{s['kappa']:.2f}"
    p = "n/a" if s["sign_test_p"] is None else f"{s['sign_test_p']:.3f}"
    say(f"{pending} judge calls made; {s['pairs']} pairs judged, {s['skipped']} skipped; candidate-previous wins: "
        f"{wins or 'none'}; kappa {kappa}, sign test p {p}: {s['call']}")
    return 0


def add_judge(sub):
    p = sub.add_parser("judge", help="judge candidate against previous runs, pairwise (needs --yes)")
    p.add_argument("--out", required=True, help="the run area holding runs.jsonl")
    p.add_argument("--yes", action="store_true", help="ask the judges (each call costs money)")
    p.add_argument("--seed", type=int, default=0, help="seeds each pair's A/B order")
    p.add_argument("--judges", default="opus,sonnet", help="comma-separated models, two for kappa")
    p.add_argument("--features-dir", help="where the features are (default bench/features), for the requests")
    p.add_argument("--claude", default="claude", help="the claude executable")
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--timeout", type=int, default=600, help="seconds before a judge call is given up")
    p.set_defaults(fn=cmd_judge)
# --- end judge ---


# --- report (B3): verdicts and report.md, AC-008 AC-010 ---
def cmd_report(args):
    from bench import report
    out = os.path.abspath(args.out)
    res = report.write(out, seed=args.seed)
    for name in res["missing"]:
        say(f"no {name} in {out}")
    for feat, f in res["features"].items():
        v = f["verdicts"]
        say(f"{feat}: cost {v['cost']['verdict']}, wall time {v['wall']['verdict']}, "
            f"mutation score {v['mutation']['verdict']}")
    if res["judging"] is not None:
        say(f"judged quality: {res['judging']['call']}")
    say(f"report in {os.path.join(out, 'report.md')}, numbers in {os.path.join(out, 'results.json')}")
    return 0


def add_report(sub):
    p = sub.add_parser("report", help="verdicts for candidate against previous, and report.md")
    p.add_argument("--out", required=True, help="the run area holding runs.jsonl")
    p.add_argument("--seed", type=int, default=0, help="seeds the bootstrap interval")
    p.set_defaults(fn=cmd_report)
# --- end report ---


def cmd_check_features(args):
    """Exit 1 when a feature fails a check: no request, a reference failing its hidden tests, too few mutants,
    or a mutant passing every hidden test (named)."""
    from bench import check_features
    only = [n.strip() for n in args.features.split(",") if n.strip()] if args.features else None
    return 0 if check_features.check(args.features_dir, only, args.jobs, log=say) else 1


def on_signal(signum, frame):
    """Stop like Ctrl-C. The flag is set before the raise, so a further signal while the cleanup runs (even inside the
    first kill) must not cut it short (it would leave a child alive and a worker waiting on it): it does nothing."""
    if procs.CANCEL.is_set():
        return
    procs.CANCEL.set()
    raise KeyboardInterrupt


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # a Windows pipe encodes with cp1252; vitest's symbols, paths and
        reconfigure = getattr(stream, "reconfigure", None)  # git's messages are not ASCII (windows-stdout-encoding)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")
    procs.reset()
    try:
        # each stops like Ctrl-C: SIGHUP is a closed terminal (none on Windows), and a shell may start us with SIGINT ignored
        for name in ("SIGINT", "SIGTERM", "SIGHUP", "SIGQUIT"):
            if hasattr(signal, name):
                signal.signal(getattr(signal, name), on_signal)
    except ValueError:  # not the main thread (main() called from a test): the caller owns the signals
        pass
    ap = argparse.ArgumentParser(prog="bench.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="print the schedule and its cost estimate")
    common(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_plan)
    p = sub.add_parser("run", help="run the schedule (needs --yes)")
    common(p)
    p.add_argument("--out", help="run area (default <tmp>/sdlc-bench/<previous>-vs-<candidate>)")
    p.add_argument("--yes", action="store_true", help="start the runs (they cost money)")
    p.add_argument("--max-cost", type=float, help="start no new run once this many USD are spent")
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--timeout", type=int, default=1800, help="seconds before a run is killed")
    p.add_argument("--claude", default="claude", help="the claude executable")
    p.add_argument("--model", default="sonnet")
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("score", help="score each recorded run: mutation, hidden and existing tests, lines changed")
    p.add_argument("--out", required=True, help="the run area `run` wrote")
    p.add_argument("--features-dir", help="where the features are (default bench/features)")
    p.add_argument("--jobs", type=int, default=2, help="runs scored at once")
    p.add_argument("--timeout", type=int, default=600, help="seconds before one test command counts as hung")
    p.set_defaults(fn=cmd_score)
    add_judge(sub)
    add_report(sub)
    # check-features (B5)
    p = sub.add_parser("check-features", help="check each feature's reference and mutants against its hidden tests")
    p.add_argument("--features-dir", help="where the features are (default bench/features)")
    p.add_argument("--features", help="comma-separated feature names (default: all)")
    p.add_argument("--jobs", type=int, default=4, help="features checked at once")
    p.set_defaults(fn=cmd_check_features)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (features_mod.FeatureError, RunError, ValueError) as e:
        print(f"bench: {e}", file=sys.stderr)
        return 2
    except OSError as e:  # a failed copy, a folder something holds: a message, never a traceback
        print(f"bench: {e}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, procs.Cancelled):
        procs.cancel_all()
        print("bench: interrupted: nothing further started, running commands killed; runs already recorded are "
              "kept, rerun the same command to resume", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
