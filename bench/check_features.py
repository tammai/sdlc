"""bench.py check-features: every feature has a request, a reference that passes its hidden tests and at least
MIN_MUTANTS mutants that each fail at least one of them (BENCH-07 AC-011). A mutant the seeded repo's own tests
already kill is named and fails too: it would be killed in every run, whatever the run's tests do (review r1, M5).
Mutants that fail exactly the same set of hidden tests (vitest's per-test results) fail the check too: they are one
defect counted twice, which weights one assertion by the number of its clones (review r2, M1).

Works in a scratch copy of each feature's repo, never in the feature's own folder. The impl swap follows the
feature.json contract (bench/README.md): delete every file matching `impl` and not `tests`, copy `reference/` over
the repo root, then a mutant's files over that (its WHY.md stays out).
"""
import os
import shutil
import subprocess
import tempfile

from bench import features as features_mod
from bench import procs
from bench import hidden as hidden_mod
from bench.globs import SKIP_DIRS
from bench.mutation import impl_swap  # the contract's swap, shared with `score`
from bench.runner import BENCH_ID, _rmtree, git

MIN_MUTANTS = 15
TIMEOUT = 600


def _exec(argv, cwd):
    """(exit code, output tail); a missing command is exit 127, a hung one exit 124."""
    try:
        p = procs.run(argv, cwd=cwd, timeout=TIMEOUT, text=True)
    except OSError as e:
        return 127, str(e)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {TIMEOUT}s"
    return p.returncode, (p.stdout + p.stderr).strip()[-400:]


def hidden_run(feature, repo, scratch, use_count=True):
    """The hidden tests' result dict, read by the same reader `score` uses (bench/hidden.py)."""
    return hidden_mod.read(feature, repo, os.path.join(scratch, "hidden-report.json"),
                           lambda argv, cwd: _exec(argv, cwd)[0], use_count)


def hidden_result(feature, repo, scratch, use_count=True):
    """(passed, total) of the hidden tests."""
    got = hidden_run(feature, repo, scratch, use_count)
    return got["passed"], got["total"] or 0


def clones(failing):
    """Groups of mutants (names, sorted) that fail exactly the same non-empty set of hidden tests.

    `failing` maps a mutant to its failed tests' names, or None when the report doesn't name them (then it is left
    out: a feature whose hidden test is one exit code has nothing to tell mutants apart by)."""
    groups = {}
    for name, failed in sorted(failing.items()):
        if failed:
            groups.setdefault(tuple(failed), []).append(name)
    return [names for names in groups.values() if len(names) > 1]


def _all_pass(result):
    return result[1] > 0 and result[0] == result[1]


def _reset(repo):
    git(repo, "checkout", "-q", "--", ".")
    git(repo, "clean", "-fdq")  # not -x: the git-ignored install output stays


def contract_problems(feature):
    probs = []
    if not isinstance(feature.get("impl"), list) or not feature["impl"]:
        probs.append("'impl' must be a non-empty list of globs")
    hidden = feature.get("hidden")
    if not isinstance(hidden, dict) or not isinstance(hidden.get("files"), dict) or not hidden["files"] \
            or not isinstance(hidden.get("command"), list) or not hidden["command"]:
        probs.append("'hidden' must have 'files' and 'command'")
    else:
        for src in hidden["files"].values():
            if not os.path.isfile(os.path.join(feature["dir"], src)):
                probs.append(f"hidden file {src} is missing")
        count = hidden.get("count")
        if hidden.get("report") == "vitest" and (isinstance(count, bool) or not isinstance(count, int) or count < 1):
            probs.append("'hidden.count' (how many tests the hidden file holds) is missing")
    if not os.path.isdir(os.path.join(feature["dir"], feature.get("reference") or "reference")):
        probs.append("no reference folder")
    return probs


def check_one(feature):
    """{'name', 'ok', 'line', 'survivors'} for one feature."""
    name = feature["name"]
    mdir = os.path.join(feature["dir"], feature.get("mutants") or "mutants")
    mutants = sorted(n for n in os.listdir(mdir) if os.path.isdir(os.path.join(mdir, n))) \
        if os.path.isdir(mdir) else []
    probs = contract_problems(feature)
    if len(mutants) < MIN_MUTANTS:
        probs.append(f"{len(mutants)} mutants, needs at least {MIN_MUTANTS}")
    if probs:
        return {"name": name, "ok": False, "survivors": [], "line": f"{name}: FAIL: {'; '.join(probs)}"}
    scratch = tempfile.mkdtemp(prefix=f"bench-check-{name}-")
    try:
        repo = os.path.join(scratch, "repo")
        shutil.copytree(feature["repo_dir"], repo, symlinks=True, ignore=shutil.ignore_patterns(*SKIP_DIRS))
        git(repo, "init", "-q")
        for k, v in BENCH_ID.items():
            git(repo, "config", k, v)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "seeded repo")
        if feature.get("install"):
            code, tail = _exec(feature["install"], repo)
            if code != 0:
                return {"name": name, "ok": False, "survivors": [],
                        "line": f"{name}: FAIL: install {' '.join(feature['install'])} exited {code}: {tail}"}
        seeded = hidden_result(feature, repo, scratch)
        if _all_pass(seeded):
            probs.append("the seeded repo already passes every hidden test")
        _reset(repo)
        impl_swap(repo, feature)
        ref = hidden_result(feature, repo, scratch, use_count=False)
        if not _all_pass(ref):
            probs.append(f"the reference passes {ref[0]}/{ref[1]} hidden tests")
        count = feature["hidden"].get("count")
        if isinstance(count, int) and ref[1] != count:
            probs.append(f"hidden.count is {count} but the reference's run has {ref[1]} hidden tests")
        existing = feature.get("existing_tests")
        if isinstance(existing, dict) and existing.get("command"):
            code, tail = _exec(existing["command"], repo)
            if code != 0:
                probs.append(f"the reference fails the repo's existing tests: {tail}")
        if not _all_pass(ref):
            return {"name": name, "ok": False, "survivors": [], "line": f"{name}: FAIL: {'; '.join(probs)}"}
        survivors, seeded_killed, failing = [], [], {}
        for m in mutants:
            _reset(repo)
            impl_swap(repo, feature, m)
            got = hidden_run(feature, repo, scratch)
            failing[m] = got.get("failed")
            if _all_pass((got["passed"], got["total"] or 0)):
                survivors.append(m)
            elif isinstance(existing, dict) and existing.get("command") and _exec(existing["command"], repo)[0] != 0:
                seeded_killed.append(m)
        if survivors:
            probs.append(f"{len(survivors)} mutants pass every hidden test: {', '.join(survivors)}")
        if seeded_killed:
            probs.append(f"{len(seeded_killed)} mutants the seeded repo's own tests already kill (they would be "
                         f"killed in every run): {', '.join(seeded_killed)}")
        same = clones(failing)
        if same:
            probs.append(f"{sum(len(g) for g in same)} mutants fail the same hidden tests as another (one defect "
                         f"counted more than once): " + "; ".join(" = ".join(g) for g in same))
        killed = f"{len(mutants) - len(survivors)}/{len(mutants)} mutants fail at least one"
        line = (f"{name}: {'FAIL: ' + '; '.join(probs) + '; ' if probs else 'ok: '}reference passes "
                f"{ref[0]}/{ref[1]} hidden tests; {killed}")
        return {"name": name, "ok": not probs, "survivors": survivors, "seeded_killed": seeded_killed,
                "line": line}
    finally:
        _rmtree(scratch)


def check(features_dir=None, only=None, jobs=4, log=print):
    """Check the features, one line each; True when all pass. A malformed feature raises FeatureError."""
    feats = features_mod.load(features_dir, only)
    done = {}
    for feat, result, error in procs.pool_results(check_one, feats, jobs):
        if error is not None:
            raise error
        done[feat["name"]] = result
    results = [done[f["name"]] for f in feats]
    for r in results:
        log(r["line"])
    return all(r["ok"] for r in results)
