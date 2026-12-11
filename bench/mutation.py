"""Mutation score of a run's own tests (BENCH-07 AC-006): swap the run's code for the feature's reference, then for
each mutant (the reference with one plausible defect), and count the mutants the run's tests catch.

Every step works in a scratch copy of the run's repo, never in the repo itself.
"""
import os
import shutil
import signal
import subprocess

from bench import globs

INSTALL_OUTPUT = "node_modules"  # feature.json's `install` runs in a copy that has no such folder yet


class ScoreError(Exception):
    """A run can't be scored (its repo is gone, its feature lacks the contract, an install failed)."""


def run_cmd(argv, cwd, timeout):
    """Run a command, output discarded. Returns (exit code, timed_out); a timeout kills its whole process group."""
    kw = {"start_new_session": True} if os.name == "posix" else {}
    try:
        # no bytecode cache: a mutant the same size as the file it replaces, swapped in the same second, would run
        # the cached bytecode of the code before it
        proc = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), **kw)
    except OSError as e:
        raise ScoreError(f"can't run {argv[0]!r} in {cwd}: {e}") from None
    try:
        return proc.wait(timeout=timeout), False
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                proc.kill()
        else:
            proc.kill()
        proc.wait()
        return None, True


def copy_repo(src, dest, feature, timeout):
    """A scratch copy of a repo (its .git too), with the feature's `install` run in it when needed."""
    if not os.path.isdir(src):
        raise ScoreError(f"no repo at {src}")
    shutil.copytree(src, dest, symlinks=True)
    install = feature.get("install")
    if install and not os.path.isdir(os.path.join(dest, INSTALL_OUTPUT)):
        code, timed_out = run_cmd(install, dest, timeout)
        if code != 0:
            raise ScoreError(f"install {' '.join(install)} failed in {dest}"
                             f"{' (timed out)' if timed_out else f' with exit {code}'}")
    return dest


def overlay(src, dest):
    """Copy the tree at src over dest; returns the relative paths written. A mutant's WHY.md is not copied."""
    written = []
    for dirpath, _, names in os.walk(src):
        for n in names:
            full = os.path.join(dirpath, n)
            rel = os.path.relpath(full, src)
            if rel == "WHY.md":
                continue
            target = os.path.join(dest, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(full, target)
            written.append(rel)
    return written


def impl_swap(repo, feature, mutant=None):
    """Replace the run's code in a scratch copy: delete `impl` minus `tests`, copy the reference, then the mutant."""
    for rel in globs.files(repo, feature["impl"]):
        if not globs.match(rel, feature["tests"]):
            os.remove(os.path.join(repo, rel))
    written = overlay(os.path.join(feature["dir"], feature["reference"]), repo)
    if mutant:
        written += overlay(os.path.join(feature["dir"], feature["mutants"], mutant), repo)
    return written


def mutant_names(feature):
    d = os.path.join(feature["dir"], feature["mutants"])
    if not os.path.isdir(d):
        raise ScoreError(f"{feature['name']}: no mutants folder {d}")
    return sorted(n for n in os.listdir(d) if os.path.isdir(os.path.join(d, n)))


def na(reason, total=None):
    return {"score": None, "killed": None, "total": total, "survived": [], "timed_out": [], "na_reason": reason}


def mutation_score(repo, feature, new_tests, timeout):
    """Score a scratch copy of the run's repo, as the run left it; the copy is changed in place.

    `new_tests`: the run's test files beyond the base's. Calibration first: n/a without them, when the run's own suite
    is red, or when the reference fails that suite (its tests lean on the run's own code, not the request's behaviour).
    """
    names = mutant_names(feature)
    if not new_tests:
        return na("no tests", len(names))
    cmd = feature["test_command"]
    code, _ = run_cmd(cmd, repo, timeout)
    if code != 0:
        return na("own suite red", len(names))
    written = impl_swap(repo, feature)
    code, _ = run_cmd(cmd, repo, timeout)
    if code != 0:
        return na("tests coupled to the run's own code", len(names))
    killed, survived, timed_out = 0, [], []
    for name in names:
        for rel in written:  # the last mutant's files that the reference doesn't hold would outlive the swap
            p = os.path.join(repo, rel)
            if os.path.exists(p):
                os.remove(p)
        written = impl_swap(repo, feature, name)
        code, hung = run_cmd(cmd, repo, timeout)
        if hung:
            timed_out.append(name)
        if hung or code != 0:
            killed += 1
        else:
            survived.append(name)
    total = len(names)
    return {"score": round(killed / total, 4) if total else None, "killed": killed, "total": total,
            "survived": survived, "timed_out": timed_out, "na_reason": None if total else "no mutants"}
