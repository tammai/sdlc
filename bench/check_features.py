"""bench.py check-features: every feature has a request, a reference that passes its hidden tests and at least
MIN_MUTANTS mutants that each fail at least one of them (BENCH-07 AC-011).

Works in a scratch copy of each feature's repo, never in the feature's own folder. The impl swap follows the
feature.json contract (bench/README.md): delete every file matching `impl` and not `tests`, copy `reference/` over
the repo root, then a mutant's files over that (its WHY.md stays out).
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

from bench import features as features_mod
from bench.runner import BENCH_ID, _rmtree, git

MIN_MUTANTS = 15
SKIP_DIRS = {".git", "node_modules"}  # never impl files, and node_modules is slow to walk
TIMEOUT = 600


def glob_match(pattern, path):
    """`**` crosses folders (and `**/` may match none), `*` and `?` stay inside one; paths use `/`."""
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.fullmatch("".join(out), path) is not None


def _matches(globs, rel):
    return any(glob_match(g, rel) for g in globs or [])


def _files(root):
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            full = os.path.join(dirpath, name)
            yield full, os.path.relpath(full, root).replace(os.sep, "/")


def _copy_over(src, dest, skip=()):
    for full, rel in _files(src):
        if rel in skip:
            continue
        target = os.path.join(dest, *rel.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(full, target)


def impl_swap(feature, repo, mutant=None):
    """Replace the repo's impl files by the reference, then by one mutant's files when given."""
    for full, rel in list(_files(repo)):
        if _matches(feature.get("impl"), rel) and not _matches(feature.get("tests"), rel):
            os.remove(full)
    _copy_over(os.path.join(feature["dir"], feature.get("reference") or "reference"), repo)
    if mutant:
        _copy_over(mutant, repo, skip={"WHY.md"})


def _exec(argv, cwd):
    """(exit code, output tail); a missing command is exit 127, a hung one exit 124."""
    argv = [shutil.which(argv[0]) or argv[0], *argv[1:]]
    try:
        p = subprocess.run(argv, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace",
                           timeout=TIMEOUT, stdin=subprocess.DEVNULL)
    except OSError as e:
        return 127, str(e)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {TIMEOUT}s"
    return p.returncode, (p.stdout + p.stderr).strip()[-400:]


def hidden_result(feature, repo, scratch):
    """(passed, total) of the hidden tests, copied into the repo first."""
    hidden = feature["hidden"]
    for dest, src in hidden["files"].items():
        target = os.path.join(repo, *dest.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(os.path.join(feature["dir"], src), target)
    report = os.path.join(scratch, "hidden-report.json")
    if os.path.exists(report):
        os.remove(report)
    code, _ = _exec([a.replace("{report}", report) for a in hidden["command"]], repo)
    if hidden.get("report") == "vitest":
        try:
            with open(report, encoding="utf-8") as f:
                data = json.load(f)
            passed, total = int(data.get("numPassedTests") or 0), int(data.get("numTotalTests") or 0)
        except (OSError, ValueError, TypeError):
            return 0, 0
        return (passed, total) if code == 0 else (min(passed, total - 1) if total else 0, total)
    return (1, 1) if code == 0 else (0, 1)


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
        impl_swap(feature, repo)
        ref = hidden_result(feature, repo, scratch)
        if not _all_pass(ref):
            probs.append(f"the reference passes {ref[0]}/{ref[1]} hidden tests")
        existing = feature.get("existing_tests")
        if isinstance(existing, dict) and existing.get("command"):
            code, tail = _exec(existing["command"], repo)
            if code != 0:
                probs.append(f"the reference fails the repo's existing tests: {tail}")
        if not _all_pass(ref):
            return {"name": name, "ok": False, "survivors": [], "line": f"{name}: FAIL: {'; '.join(probs)}"}
        survivors = []
        for m in mutants:
            _reset(repo)
            impl_swap(feature, repo, os.path.join(mdir, m))
            if _all_pass(hidden_result(feature, repo, scratch)):
                survivors.append(m)
        if survivors:
            probs.append(f"{len(survivors)} mutants pass every hidden test: {', '.join(survivors)}")
        killed = f"{len(mutants) - len(survivors)}/{len(mutants)} mutants fail at least one"
        line = (f"{name}: {'FAIL: ' + '; '.join(probs) + '; ' if probs else 'ok: '}reference passes "
                f"{ref[0]}/{ref[1]} hidden tests; {killed}")
        return {"name": name, "ok": not probs, "survivors": survivors, "line": line}
    finally:
        _rmtree(scratch)


def check(features_dir=None, only=None, jobs=4, log=print):
    """Check the features, one line each; True when all pass. A malformed feature raises FeatureError."""
    feats = features_mod.load(features_dir, only)
    with ThreadPoolExecutor(max(1, jobs)) as ex:
        results = list(ex.map(check_one, feats))
    for r in results:
        log(r["line"])
    return all(r["ok"] for r in results)
