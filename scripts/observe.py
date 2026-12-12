#!/usr/bin/env python3
"""sdlc observe: after the owner merged a feature, check it against its own record and report (spec 14, CLP-FR-011..013).

Usage: python3 observe.py [--root DIR] due              -> {"due": [{feature, url, merged_at}], "errors": [...]}
       python3 observe.py [--root DIR] run FEATURE [--timeout S]
                                                        -> {"feature", "verdict", "checks": [...], "queued": [...], "report"}
`due`: features whose state says `Status: done`, whose PR (`gh pr list --state merged`, one call, matched by the
branch named after the feature) is merged, and that have no `observed` event; newest merge first.
`run`: each check with its evidence in <work>/observe.md:
  - CI on the merge commit and on the default branch's head (`gh run list --commit`);
  - each acceptance test's Run command from the change file, run on the default branch's head in a detached temporary
    worktree (`git worktree add --detach`, removed after, also on failure), never in the owner's checkout, each under
    config `review_budget` (or --timeout); a `manual` row is listed, not run. One that fails at head is run again at
    the merge commit in the same worktree: failing there too is `regressed`, passing there is `inconclusive` (a later
    merge broke it);
  - <work>/release.md's smoke-test line, when the feature was deployed;
  - the linked issue (`gh-<n>` in the feature's name): open again after the merge is `regressed`; comments after the
    merge are listed;
  - outside signals only when config `observe.signals` names them: listed for the command to read, never read here.
The verdict is `holds` (every check passes), `regressed` (a test or CI that passed fails now, or the issue is open
again) or `inconclusive` (a check couldn't run or tell). `state.py log FEATURE "observed: <verdict>" --type observed`
records it; each failing or unrunnable check becomes one `new` queue row, source `observe:<feature>#<n>`, through
intake.py. Nothing else changes: no switch of the owner's checkout, commit, push, revert, deploy, reopen or comment
(D3). Prints one JSON object. Exit 0 ran (whatever the verdict), 1 refused, 2 usage. Stdlib only, Python 3.9+.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
import intake  # noqa: E402  (sibling script: the queue's one writer)
import sdlc_layout  # noqa: E402  (where the feature's state and documents live)
import state as state_py  # noqa: E402  (sibling script: the observed event)

FEATURE_RE = re.compile(r"[a-z0-9][a-z0-9-]*")


class Refused(Exception):
    pass


def gh_json(root, *args):
    """gh's JSON output, or raises Refused naming why it couldn't be read."""
    gh = shutil.which("gh")
    if not gh:
        raise Refused("gh isn't on PATH")
    try:
        p = subprocess.run([gh, *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Refused(f"gh {' '.join(args[:2])} didn't run: {e}")
    if p.returncode != 0:
        raise Refused(f"gh {' '.join(args[:2])} failed: {(p.stderr or '').strip()[:200]}")
    try:
        return json.loads(p.stdout or "null")
    except ValueError:
        raise Refused(f"gh {' '.join(args[:2])} printed something other than JSON")


def git(root, *args):
    import gitq  # noqa: PLC0415  (hooks/: the one way to run git)
    code, out, err = gitq.run(root, *args)
    return code, out.strip(), err.strip()


def observed(root, feature):
    try:
        with open(state_py.contract_paths(root, feature)[1], encoding="utf-8") as f:
            return any(json.loads(line).get("type") == "observed" for line in f if line.strip())
    except (OSError, ValueError, AttributeError):
        return False


def state_text(root, where):
    try:
        with open(os.path.join(root, where["state"]), encoding="utf-8-sig") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""


def merged_prs(root):
    """{branch: pr} for merged PRs, newest first, in one gh call."""
    prs = gh_json(root, "pr", "list", "--state", "merged", "--limit", "200", "--json",
                  "headRefName,state,url,mergeCommit,mergedAt")
    return {p["headRefName"]: p for p in prs if isinstance(p, dict) and str(p.get("state", "")).upper() == "MERGED"
            and isinstance(p.get("headRefName"), str)} if isinstance(prs, list) else {}


def due(root):
    errors, out = [], []
    try:
        merged = merged_prs(root)
    except Refused as e:
        return {"due": [], "errors": [str(e)]}
    for name, where in sorted(sdlc_layout.features(root).items()):
        text = state_text(root, where)
        if not sdlc_layout.is_done(text) or observed(root, name):
            continue
        pr = merged.get(name)
        if pr:
            out.append({"feature": name, "url": pr.get("url"), "merged_at": pr.get("mergedAt")})
    out.sort(key=lambda d: d.get("merged_at") or "", reverse=True)
    return {"due": out, "errors": errors}


def the_pr(root, feature):
    prs = gh_json(root, "pr", "list", "--head", feature, "--state", "all", "--limit", "1", "--json",
                  "headRefName,state,url,mergeCommit,mergedAt")
    pr = prs[0] if isinstance(prs, list) and prs and isinstance(prs[0], dict) else None
    if not pr or str(pr.get("state", "")).upper() != "MERGED":
        raise Refused(f"{feature}'s PR isn't merged ({pr.get('state') if pr else 'no PR for branch ' + feature}): "
                      "observe runs after the owner merges")
    oid = (pr.get("mergeCommit") or {}).get("oid") if isinstance(pr.get("mergeCommit"), dict) else None
    if not isinstance(oid, str) or not re.fullmatch(r"[0-9a-f]{7,40}", oid):
        raise Refused(f"{feature}'s PR has no merge commit gh can name")
    return pr, oid


def default_head(root):
    """(branch, commit) of the default branch: origin's when there is one, else the local branch."""
    code, ref, _ = git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    branch = ref.split("/", 1)[1] if code == 0 and "/" in ref else None
    for candidate in ([f"origin/{branch}", branch] if branch else []) + ["origin/main", "main", "origin/master", "master"]:
        code, sha, _ = git(root, "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}")
        if code == 0 and sha:
            return candidate, sha
    raise Refused("no default branch found (origin/HEAD, main or master)")


def ci_check(root, name, sha):
    try:
        runs = gh_json(root, "run", "list", "--commit", sha, "--json", "name,status,conclusion")
    except Refused as e:
        return {"check": name, "result": "inconclusive", "evidence": str(e)}
    if not isinstance(runs, list) or not runs:
        return {"check": name, "result": "inconclusive", "evidence": f"no CI run on {sha[:9]}"}
    bad = [f"{r.get('name')}: {r.get('conclusion') or r.get('status')}" for r in runs if isinstance(r, dict)
           and (r.get("status") != "completed" or r.get("conclusion") not in ("success", "skipped", "neutral"))]
    pending = [b for b in bad if not any(c in b for c in ("failure", "cancelled", "timed_out"))]
    if bad and len(pending) == len(bad):
        return {"check": name, "result": "inconclusive", "evidence": "; ".join(bad)}
    return {"check": name, "result": "regressed" if bad else "pass",
            "evidence": "; ".join(bad) if bad else f"{len(runs)} run(s) green on {sha[:9]}"}


def test_checks(root, feature, where, head, merge, timeout):
    import verify  # noqa: PLC0415  (sibling script: the acceptance-test table and its command runner)
    change = verify.read(os.path.join(root, where["change"])) or ""
    rows = verify.test_rows(verify.acceptance_map(change)) or []
    if not rows:
        return [{"check": "acceptance tests", "result": "inconclusive", "evidence": f"no table in {where['change']}"}]
    checks = [{"check": r["ac"], "result": "listed", "evidence": f"manual: {r['run']}"} for r in rows if r["manual"]]
    runnable = [r for r in rows if not r["manual"]]
    if not runnable:
        return checks
    tmp = tempfile.mkdtemp(prefix="sdlc-observe-")
    os.rmdir(tmp)  # git makes the folder
    try:
        code, _, err = git(root, "worktree", "add", "--detach", "--quiet", tmp, head)
        if code != 0:
            return checks + [{"check": r["ac"], "result": "inconclusive", "evidence": f"no worktree at head: {err}"}
                             for r in runnable]
        failed = []
        for r in runnable:
            code, out = verify.run(r["run"], tmp, timeout)
            if code == 0:
                checks.append({"check": r["ac"], "result": "pass", "evidence": f"`{r['run']}` exit 0 at head"})
            elif code == 124:
                checks.append({"check": r["ac"], "result": "inconclusive", "evidence": f"`{r['run']}` {out}"})
            else:
                failed.append((r, code, out))
        if failed:
            code, _, err = git(tmp, "checkout", "--detach", "--quiet", merge)
            for r, at_head, out in failed:
                if code != 0:
                    checks.append({"check": r["ac"], "result": "inconclusive",
                                   "evidence": f"exit {at_head} at head; merge commit not checked out: {err}"})
                    continue
                again, _ = verify.run(r["run"], tmp, timeout)
                tail = out.strip().splitlines()[-1][:200] if out.strip() else ""
                if again == 0:
                    checks.append({"check": r["ac"], "result": "inconclusive",
                                   "evidence": f"head breaks `{r['run']}` (exit {at_head}: {tail}), it passes at "
                                               f"{feature}'s merge {merge[:9]}: a later merge broke it"})
                else:
                    checks.append({"check": r["ac"], "result": "regressed" if again != 124 else "inconclusive",
                                   "evidence": f"`{r['run']}` exit {at_head} at head and {again} at the merge: {tail}"})
    finally:
        git(root, "worktree", "remove", "--force", tmp)
        if os.path.isdir(tmp):
            shutil.rmtree(tmp, ignore_errors=True)
        git(root, "worktree", "prune")
    order = {r["ac"]: i for i, r in enumerate(rows)}
    return sorted(checks, key=lambda c: order.get(c["check"], 0))


def release_check(root, where):
    rel = where["work"].rstrip("/") + "/release.md"
    if intake.through_link(root, rel) or not os.path.isfile(os.path.join(root, rel)):
        return None
    try:
        with open(os.path.join(root, rel), encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        return {"check": "release.md smoke test", "result": "inconclusive", "evidence": f"can't read {rel}: {e}"}
    m = re.search(r"smoke[- ]test[^\n]*?\b(pass|passed|fail|failed)\b", text, re.I)
    if not m:
        return {"check": "release.md smoke test", "result": "inconclusive", "evidence": f"no smoke-test result in {rel}"}
    ok = m.group(1).lower().startswith("pass")
    return {"check": "release.md smoke test", "result": "pass" if ok else "regressed", "evidence": m.group(0).strip()}


def issue_check(root, feature, merged_at):
    m = re.search(r"(?<![a-z0-9])gh-(\d+)(?![0-9])", feature)
    if not m:
        return None
    name = f"issue gh-{m.group(1)}"
    try:
        issue = gh_json(root, "issue", "view", m.group(1), "--json", "state,comments")
    except Refused as e:
        return {"check": name, "result": "inconclusive", "evidence": str(e)}
    if not isinstance(issue, dict):
        return {"check": name, "result": "inconclusive", "evidence": "gh issue view printed no issue"}
    later = [c for c in issue.get("comments") or [] if isinstance(c, dict) and merged_at
             and str(c.get("createdAt") or "") > merged_at]
    note = f"; {len(later)} comment(s) after the merge" if later else ""
    if str(issue.get("state", "")).upper() == "OPEN":
        return {"check": name, "result": "regressed", "evidence": f"open after the merge{note}"}
    return {"check": name, "result": "pass", "evidence": f"{str(issue.get('state', '')).lower() or 'closed'}{note}"}


def verdict(checks):
    results = {c["result"] for c in checks}
    return "regressed" if "regressed" in results else "inconclusive" if "inconclusive" in results else "holds"


def write_report(root, where, feature, pr, merge, head_name, head, checks, result, signals):
    findings = [c for c in checks if c["result"] in ("regressed", "inconclusive")]
    lines = [f"# Observe: {feature}", "", f"Verdict: {result}", "",
             f"PR {pr.get('url')} merged {pr.get('mergedAt') or ''} as {merge[:9]}; checked against {head_name} at "
             f"{head[:9]}.", "", "| Check | Result | Evidence |", "|---|---|---|"]
    lines += [f"| {c['check']} | {c['result']} | {c['evidence'].replace('|', '/')} |" for c in checks]
    if signals:
        lines += ["", "Outside signals to read (config `observe.signals`): " + ", ".join(signals)]
    lines += ["", "## Findings", ""]
    lines += [f"- observe:{feature}#{n} {c['check']}: {c['evidence']}" for n, c in enumerate(findings, 1)] or ["- none"]
    rel = where["work"].rstrip("/") + "/observe.md"
    if intake.through_link(root, rel):
        raise Refused(f"{rel} is a link, or under one")
    state_py.write_atomic(os.path.join(root, rel), "\n".join(lines) + "\n")
    return rel, findings


def run(root, feature, timeout=None):
    if not FEATURE_RE.fullmatch(feature or ""):
        raise Refused("a feature name is lowercase letters, digits and dashes")
    where = sdlc_layout.features(root).get(feature)
    if not where:
        raise Refused(f"no feature named {feature}")
    if not sdlc_layout.is_done(state_text(root, where)):
        raise Refused(f"{feature} isn't done: observe runs after Ship and the owner's merge")
    pr, merge = the_pr(root, feature)
    head_name, head = default_head(root)
    import sdlc_scopes  # noqa: PLC0415
    budget = timeout or sdlc_scopes.review_budget(sdlc_scopes.gate_root(root) or root)
    checks = [ci_check(root, "CI on the merge commit", merge), ci_check(root, f"CI on {head_name}", head)]
    checks += test_checks(root, feature, where, head, merge, budget)
    checks += [c for c in (release_check(root, where), issue_check(root, feature, pr.get("mergedAt"))) if c]
    cfg = intake.config(root)
    signals = cfg.get("observe", {}).get("signals") if isinstance(cfg.get("observe"), dict) else None
    signals = [str(s) for s in signals if isinstance(s, str)] if isinstance(signals, list) else []
    result = verdict(checks)
    report, findings = write_report(root, where, feature, pr, merge, head_name, head, checks, result, signals)
    queued = []
    for n, c in enumerate(findings, 1):
        try:
            queued.append(intake.add(root, f"Observe {feature}: {c['check']} {c['result']} ({c['evidence'][:160]})",
                                     f"observe:{feature}#{n}", "S", "high" if c["result"] == "regressed" else "normal",
                                     f"observe {c['result']}")["id"])
        except intake.Refused as e:
            queued.append(f"not queued: {e}")
    logged = _log(root, feature, result)
    return {"feature": feature, "verdict": result, "checks": checks, "queued": queued, "report": report,
            "signals": signals, **({"log_error": logged} if logged else {})}


def _log(root, feature, result):
    """The observed event through state.py, as its own process (it prints its own JSON); None, or why it failed."""
    p = subprocess.run([sys.executable, os.path.join(HERE, "state.py"), "--root", root, "log", feature,
                        f"observed: {result}", "--type", "observed"], capture_output=True, encoding="utf-8",
                       errors="replace")
    return None if p.returncode == 0 else (p.stdout or p.stderr).strip()[:300]


class Parser(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps({"ok": False, "error": f"usage: {message}"}))
        sys.exit(2)


def main(argv=None):
    ap = Parser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("due")
    s = sub.add_parser("run"); s.add_argument("feature"); s.add_argument("--timeout", type=int)
    for p in sub.choices.values():
        p.error = ap.error
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    root = os.path.abspath(a.root)
    try:
        out = due(root) if a.cmd == "due" else run(root, a.feature, a.timeout)
    except (Refused, intake.Refused) as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1
    except Exception as e:  # never a traceback: a caller parses stdout
        print(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        return 1
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
