"""sdlc's benchmark: previous release, candidate and vanilla Claude Code on fixed features (BENCH-07).

    python3 bench/bench.py plan --previous sdlc--v3.29.1 --candidate HEAD [--tier release|full] [--json]
    python3 bench/bench.py run  --previous sdlc--v3.29.1 --candidate HEAD --out <dir> --yes [--max-cost 20]
    python3 bench/bench.py score --out <dir> [--jobs 2]

A real run spends money: `run` prints the estimate and starts nothing without --yes. See bench/README.md.
"""
import argparse
import json
import os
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
from bench import schedule  # noqa: E402
from bench.runner import Runner, RunError  # noqa: E402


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
    if not args.yes:
        say(f"estimate: ${plan['estimate_usd']:.2f} for {len(plan['runs'])} runs (plus one /sdlc:setup per "
            f"version and repo). Nothing started: pass --yes to run it.")
        return 2
    out = args.out or os.path.join(tempfile.gettempdir(), "sdlc-bench",
                                   f"{schedule.safe(args.previous)}-vs-{schedule.safe(args.candidate)}")
    os.makedirs(out, exist_ok=True)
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


def main(argv=None):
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
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (features_mod.FeatureError, RunError, ValueError) as e:
        print(f"bench: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
