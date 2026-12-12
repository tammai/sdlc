"""Score each recorded run (BENCH-07 AC-006, AC-007): mutation score, hidden tests, the seeded repo's existing tests,
and lines changed in and outside the request. `scores.jsonl` gets one line per run, appended by this process only.

Every step works in a scratch copy of the run's repo: the run's own repo is only read.
"""
import os
import shutil
import tempfile

from bench import globs, mutation, procs
from bench import hidden as hidden_mod
from bench.mutation import ScoreError
from bench.runner import append_jsonl, read_jsonl

CONTRACT = ("impl", "tests", "test_command", "reference", "mutants")


def _git(repo, *args, text=True):
    p = procs.run(["git", "-c", "core.quotePath=false", *args], cwd=repo)
    if p.returncode != 0:
        raise ScoreError(f"git {' '.join(args)} in {repo}: {p.stderr.decode('utf-8', 'replace').strip()}")
    return p.stdout.decode("utf-8", "replace") if text else p.stdout


def parse_numstat(out):
    """`git diff --numstat -z` (without renames) as [(added, removed, path)]; a binary file counts 0 lines."""
    rows = []
    for entry in out.split("\0"):
        if not entry:
            continue
        added, removed, path = entry.split("\t", 2)
        rows.append((int(added) if added.isdigit() else 0, int(removed) if removed.isdigit() else 0, path))
    return rows


def counted(path):
    return not globs.not_the_work(path)


def diff_rows(repo, base):
    """Every change since base in a scratch copy, committed or not (untracked files included: it stages them all)."""
    _git(repo, "add", "-A")
    return parse_numstat(_git(repo, "diff", "--cached", "--numstat", "-z", "--no-renames", base))


def lines(rows, request_paths):
    rows = [r for r in rows if counted(r[2])]
    changed = sum(a + d for a, d, _ in rows)
    outside = None if request_paths is None else sum(a + d for a, d, p in rows if not globs.match(p, request_paths))
    return changed, outside


def hidden_tests(repo, feature, report_path, timeout):
    """The feature's hidden tests run in `repo`: {'passed', 'total'} (see bench/hidden.py), None without any."""
    if not feature.get("hidden"):
        return None
    return hidden_mod.read(feature, repo, report_path, lambda argv, cwd: mutation.run_cmd(argv, cwd, timeout)[0])


def existing_green(repo, feature, base, timeout):
    """The seeded repo's own tests, restored from base (a run that edited them is judged by the originals)."""
    existing = feature.get("existing_tests")
    if not existing:
        return None
    for rel in _git(repo, "ls-tree", "-r", "--name-only", "-z", base).split("\0"):
        if rel and globs.match(rel, existing["globs"]):
            target = os.path.join(repo, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(_git(repo, "cat-file", "blob", f"{base}:{rel}", text=False))
    code, _ = mutation.run_cmd(existing["command"], repo, timeout)
    return code == 0


def score_run(rec, feature, timeout):
    missing = [k for k in CONTRACT if not feature.get(k)]
    if missing:
        raise ScoreError(f"feature {feature['name']} has no {', '.join(missing)} in its feature.json")
    repo, base = rec.get("repo"), rec.get("base")
    if not repo or not os.path.isdir(repo) or not base:
        raise ScoreError(f"no repo or base commit recorded at {repo}")
    scratch = tempfile.mkdtemp(prefix="sdlc-bench-score-")
    try:
        work = mutation.copy_repo(repo, os.path.join(scratch, "metrics"), feature, timeout)
        rows = diff_rows(work, base)
        changed, outside = lines(rows, feature.get("request_paths"))
        new_tests = [p for _, _, p in rows if os.path.isfile(os.path.join(work, p)) and not globs.not_the_work(p)
                     and globs.is_test(p, feature["tests"])]
        hidden = hidden_tests(work, feature, os.path.join(scratch, "hidden-report.json"), timeout)
        green = existing_green(work, feature, base, timeout)
        swap = mutation.copy_repo(repo, os.path.join(scratch, "mutation"), feature, timeout)
        mut = mutation.mutation_score(swap, feature, new_tests, timeout)
    finally:
        def writable(func, p, _):
            os.chmod(p, 0o700)
            func(p)
        shutil.rmtree(scratch, onerror=writable)
    return {"id": rec["id"], "feature": rec.get("feature"), "arm": rec.get("arm"), "ref": rec.get("ref"),
            "round": rec.get("round"), "outcome": rec.get("outcome"), "mutation": mut, "hidden": hidden,
            "existing_green": green, "lines_changed": changed, "lines_outside_request": outside}


def score_all(out, features, jobs=2, timeout=600, log=print):
    """Score every run in out/runs.jsonl not yet in out/scores.jsonl. Returns the errors, as `<id>: <message>`."""
    scores_path = os.path.join(out, "scores.jsonl")
    done = {r.get("id") for r in read_jsonl(scores_path)}
    pending = [r for r in read_jsonl(os.path.join(out, "runs.jsonl")) if r.get("id") and r["id"] not in done]
    log(f"{len(done)} runs already scored; {len(pending)} to go")
    errors = []
    by_name = {f["name"]: f for f in features}
    todo = []
    for rec in pending:
        if rec.get("feature") not in by_name:
            errors.append(f"{rec['id']}: no feature {rec.get('feature')!r}")
        else:
            todo.append(rec)
    for rec, row, error in procs.pool_results(lambda r: score_run(r, by_name[r["feature"]], timeout), todo, jobs):
        if error is not None:
            if not isinstance(error, (ScoreError, OSError, KeyError, TypeError, ValueError)):
                raise error
            errors.append(f"{rec['id']}: {error}")
            continue
        append_jsonl(scores_path, row)
        log(summary(row))
    return errors


def summary(row):
    m = row["mutation"]
    mut = f"mutation {m['score']} ({m['killed']}/{m['total']})" if m["na_reason"] is None \
        else f"mutation n/a ({m['na_reason']})"
    h = row["hidden"]
    hid = f"hidden {h['passed']}/{h['total']}" if h else "no hidden tests"
    ex = {True: "existing green", False: "existing RED", None: "no existing tests"}[row["existing_green"]]
    return (f"{row['id']}: {mut}, {hid}, {ex}, {row['lines_changed']} lines changed, "
            f"{row['lines_outside_request']} outside the request")

