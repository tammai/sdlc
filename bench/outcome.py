"""How a run ended: finished, stopped waiting for a person (at a named gate), or failed.

A deliberate gate is not a failure (BENCH-05): an unattended run that holds for a trust-anchor reply or at the review
round cap is reported apart, so the benchmark can count it rather than mistake it for a broken release.
"""
import glob
import os
import re
import subprocess

GATES = (
    ("trust_anchor", re.compile(r"trust[ -]anchor", re.I)),
    ("review_cap", re.compile(r"review (round )?cap|round cap", re.I)),
    ("plan_approval", re.compile(r"approve plan|plan approval|stopped for (your )?approval|waiting for approval", re.I)),
)


def _git(repo, *args):
    p = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=repo, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, p.stdout


def changed(repo, base):
    """True when the repo holds work since `base`: a commit, or a change outside .sdlc/ in the tree."""
    code, out = _git(repo, "rev-list", "--count", f"{base}..HEAD") if base else (1, "")
    commits = int(out.strip() or 0) if code == 0 else 0
    if commits:
        code, out = _git(repo, "diff", "--name-only", "-z", base, "HEAD")
        if code == 0 and any(p and not p.startswith(".sdlc/") for p in out.split("\0")):
            return True
    code, out = _git(repo, "status", "--porcelain", "-z", "--untracked-files=all")
    if code != 0:
        return False
    for entry in out.split("\0"):
        path = entry[3:] if len(entry) > 3 else ""
        if path and not path.startswith(".sdlc/"):
            return True
    return False


def active_state(repo):
    """True when an sdlc state file in the repo still says `Status: active`."""
    pats = [os.path.join(repo, ".sdlc", "state", "*.md"), os.path.join(repo, ".sdlc", "*", "state.md")]
    for pat in pats:
        for p in glob.glob(pat):
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    if re.search(r"^Status:\s*active\b", f.read(), re.M):
                        return True
            except OSError:
                continue
    return False


def classify(result, timed_out, repo, base):
    """(outcome, detail): ('failed', 'timeout'|'no result'|'error'|'nothing changed'),
    ('stopped', 'trust_anchor'|'review_cap'|'plan_approval'|'question'|'unfinished') or ('finished', '')."""
    if timed_out:
        return "failed", "timeout"
    if not isinstance(result, dict):
        return "failed", "no result"
    if result.get("is_error") or result.get("subtype") not in (None, "success"):
        return "failed", "error"
    text = result.get("result") if isinstance(result.get("result"), str) else ""
    for gate, rx in GATES:
        if rx.search(text):
            return "stopped", gate
    if text.strip().endswith("?"):
        return "stopped", "question"
    if active_state(repo):
        return "stopped", "unfinished"
    if changed(repo, base):
        return "finished", ""
    return "failed", "nothing changed"
