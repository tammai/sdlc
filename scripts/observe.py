#!/usr/bin/env python3
"""sdlc observe: after the owner merged a feature, check it against its own record and report (spec 14, CLP-FR-011..013).

Usage: python3 observe.py [--root DIR] due              -> {"due": [{feature, url, merged_at}], "errors": [...]}
       python3 observe.py [--root DIR] run FEATURE [--timeout S]
                                                        -> {"feature", "verdict", "checks": [...], "queued": [...], "report"}
A feature's PRs (feature_prs) are the ones its state file records (`## PRs`, `state.py pr`: a workbench's, one per
repo, each read in its own repo's folder as `ship.py --status` reads them) and, when the repo has a remote, this repo's
PRs from a branch named after the feature; a fork's PR from a same-named branch never counts. Each PR is listed once
(by repo and number), and a recorded one is this repo's when it is under `(workbench)` or its URL names one of this
clone's remotes: then its merge commit must be here too.
`due`: features whose state says `Status: done`, whose PRs are merged (every recorded one, at least one, and none
open; one `gh pr list --state merged` call for those with none recorded), and that have no `observed` event; newest
merge first.
`run`: refused unless the default branch's head holds the merge commit (fetch first); then each check with its
evidence, made one line, in <work>/observe.md:
  - CI on the merge commit and on the default branch's head (`gh run list --commit`); a repo with no CI (no run on
    either and no `.github/workflows/*.yml` at head) gets one `CI` row, `listed`, not two inconclusive ones;
  - each acceptance test's Run command from the change file as merged (`git show <merge>:<change>`), run on the
    default branch's head in a detached temporary worktree (`git worktree add --detach` in a private temporary
    folder, removed after, also on failure), never in the owner's checkout, each under config `review_budget` (or
    --timeout); a `manual` row is listed, not run; one whose command this machine lacks (exit 127, or 9009 from
    cmd.exe) is `inconclusive`. One that fails at head otherwise is run again at the merge commit in the same
    worktree: failing there too is `regressed`, passing there is `inconclusive` (a later merge broke it);
  - <work>/release.md's smoke-test line, when the feature was deployed;
  - the linked issue (`gh-<n>` in the feature's name): reopened after the merge (its `reopened` event) is
    `regressed`, open and never closed since is `inconclusive`; comments after the merge are listed;
  - outside signals only when config `observe.signals` names them, each a service id (`[a-z0-9-]`, others dropped):
    listed for the command to read, never read here.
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


def one_line(text, limit=400):
    """Evidence as one line (a report cell, a `## Findings` bullet, a queue cell): gh's and git's errors span lines."""
    return " ".join(str(text).split())[:limit]


def shape(pr, recorded=False, here=True):
    """{state, url, mergedAt, oid, recorded, here} of one gh PR object; oid None unless gh named a commit; `here`: the
    PR is this repo's (its merge commit belongs in this clone)."""
    pr = pr if isinstance(pr, dict) else {}
    commit = pr.get("mergeCommit") if isinstance(pr.get("mergeCommit"), dict) else {}
    oid = commit.get("oid")
    return {"state": str(pr.get("state") or "UNKNOWN").upper(), "url": str(pr.get("url") or ""),
            "mergedAt": pr.get("mergedAt") if isinstance(pr.get("mergedAt"), str) else None,
            "oid": oid if isinstance(oid, str) and re.fullmatch(r"[0-9a-f]{7,40}", oid) else None,
            "recorded": recorded, "here": here}


def recorded_prs(root, feature):
    """{name: url} of the feature's `## PRs` (sdlc_scopes.feature_prs, the one reader)."""
    import sdlc_scopes  # noqa: PLC0415  (hooks/)
    where = sdlc_layout.features(root).get(feature)
    return sdlc_scopes.feature_prs(state_text(root, where)) if where else {}


def pr_folder(root, name, url):
    """Where gh reads a recorded PR, as `ship.py --status` does: the workbench at root, an app repo in its own folder
    (a bare number names a PR only there), a full URL anywhere. Refused when that can't be told."""
    import sdlc_scopes  # noqa: PLC0415
    if name == sdlc_scopes.WORKBENCH_SCOPE:
        return root
    try:
        where = sdlc_scopes.repo_dir(root, name)
    except ValueError as e:
        raise Refused(str(e))
    if os.path.isdir(where):
        return where
    if url.isdigit():
        raise Refused(f"{name}/ isn't cloned, and its recorded PR {url} is a bare number: can't tell which repo's")
    return root


def no_remote(root):
    """Whether git says the repo has no remote at all: then no PR of its own exists to look up."""
    code, out, _ = git(root, "remote")
    return code == 0 and not out.strip()


def remote_repos(root):
    """{"<host>/<owner>/<repo>"} of this clone's remotes (lower case), from `git remote -v`: a PR whose URL names one
    of them is this repo's, so its merge commit belongs here, whatever name its `## PRs` line uses."""
    code, out, _ = git(root, "remote", "-v")
    found = set()
    for line in out.splitlines() if code == 0 else []:
        parts = line.split()
        m = re.match(r"^(?:[a-z+]+://)?(?:[^@/]+@)?([^/:]+)[:/]+(?:\d+/)?([^/]+)/([^/]+?)(?:\.git)?/?$",
                     parts[1]) if len(parts) > 1 else None
        if m:
            found.add("/".join(g.lower() for g in m.groups()))
    return found


def pr_repo(url):
    """("<host>/<owner>/<repo>", number) of a PR URL (lower case), or (None, None)."""
    m = re.match(r"^https?://([^/]+)/([^/]+)/([^/]+)/pull/(\d+)/?$", url or "", re.I)
    return ("/".join(g.lower() for g in m.groups()[:3]), int(m.group(4))) if m else (None, None)


def feature_prs(root, feature):
    """The feature's PRs (shape()): each recorded one (`gh pr view`, in its repo's folder) and this repo's PRs from a
    branch named after it (none in a repo with no remote, whose lookup gh refuses), a fork's excluded
    (`isCrossRepository`), so an open one always counts; each PR once, matched by its repo and number; [] when there
    is none. A recorded PR is this repo's (`here`) under `(workbench)` or when its URL names one of this clone's
    remotes. Raises Refused when gh can't say."""
    import sdlc_scopes  # noqa: PLC0415
    out, mine = [], None
    for name, url in recorded_prs(root, feature).items():
        pr = shape(gh_json(pr_folder(root, name, url), "pr", "view", "--json", "state,url,mergeCommit,mergedAt", "--",
                           url))
        here = name == sdlc_scopes.WORKBENCH_SCOPE
        if not here:
            mine = remote_repos(root) if mine is None else mine
            here = pr_repo(pr["url"] or url)[0] in mine
        out.append(dict(pr, here=here))
    try:
        prs = gh_json(root, "pr", "list", "--head", feature, "--state", "all", "--limit", "50", "--json",
                      "state,url,mergeCommit,mergedAt,isCrossRepository")
    except Refused:
        if no_remote(root):  # a workbench with no remote of its own: only its recorded PRs
            return out
        raise
    # this repo's PRs already read: by number (a bare `9` recorded, gh's URL in another spelling), and by URL
    numbers = {pr_repo(p["url"])[1] for p in out if p["here"]} - {None}
    numbers |= {int(u) for n, u in recorded_prs(root, feature).items() if n == sdlc_scopes.WORKBENCH_SCOPE and u.isdigit()}
    seen = {p["url"].lower() for p in out}
    for p in prs if isinstance(prs, list) else []:
        if isinstance(p, dict) and not p.get("isCrossRepository") and str(p.get("url") or "").lower() not in seen \
                and pr_repo(str(p.get("url") or ""))[1] not in numbers:
            out.append(shape(p))
            seen.add(out[-1]["url"].lower())
    return out


def is_merged(prs):
    """Every recorded PR merged, at least one PR merged, and none open."""
    return any(p["state"] == "MERGED" for p in prs) and not any(p["state"] == "OPEN" for p in prs) \
        and all(p["state"] == "MERGED" for p in prs if p["recorded"])


def merged_prs(root):
    """{branch: pr} for this repo's merged PRs (a fork's excluded), newest first, in one gh call."""
    prs = gh_json(root, "pr", "list", "--state", "merged", "--limit", "200", "--json",
                  "headRefName,state,url,mergeCommit,mergedAt,isCrossRepository")
    out = {}
    for p in prs if isinstance(prs, list) else []:
        if isinstance(p, dict) and str(p.get("state", "")).upper() == "MERGED" and isinstance(p.get("headRefName"), str) \
                and not p.get("isCrossRepository"):
            out.setdefault(p["headRefName"], p)
    return out


def due(root):
    errors, out, merged = [], [], None
    for name, where in sorted(sdlc_layout.features(root).items()):
        text = state_text(root, where)
        if not sdlc_layout.is_done(text) or observed(root, name):
            continue
        if recorded_prs(root, name):
            try:
                prs = feature_prs(root, name)
            except Refused as e:
                errors.append(f"{name}: {e}")
                continue
            if is_merged(prs):
                out.append({"feature": name, "url": prs[0]["url"],
                            "merged_at": max((p["mergedAt"] or "" for p in prs), default="") or None})
            continue
        if merged is None:
            try:
                merged = merged_prs(root)
            except Refused as e:  # said once; the features with no recorded PR can't be told this time
                errors.append(str(e))
                merged = {}
        pr = merged.get(name)
        if pr:
            out.append({"feature": name, "url": pr.get("url"), "merged_at": pr.get("mergedAt")})
    out.sort(key=lambda d: d.get("merged_at") or "", reverse=True)
    return {"due": out, "errors": errors}


def the_pr(root, feature):
    """({url, mergedAt}, merge oid or None) of a merged feature, else Refused. The oid is the merge commit in this
    repo: from the branch it must be here (a fetch away otherwise); a workbench's PRs in other repos may give none."""
    prs = feature_prs(root, feature)
    if not prs:
        raise Refused(f"no PR found for {feature}: none recorded (state.py pr) and none from a branch named {feature} "
                      "in this repo")
    if not is_merged(prs):
        raise Refused(f"{feature}'s PR isn't merged ({', '.join(p['state'].lower() + ' ' + p['url'] for p in prs)}): "
                      "observe runs after the owner merges")
    merged = [p for p in prs if p["state"] == "MERGED"]
    local = [p["oid"] for p in merged if p["here"] and p["oid"]
             and git(root, "cat-file", "-e", f"{p['oid']}^{{commit}}")[0] == 0]
    if not local and any(p["here"] for p in merged):  # only a workbench whose PRs are all in other repos has none
        raise Refused(f"{feature}'s merge commit isn't in this clone: fetch the default branch first")
    pr = {"url": ", ".join(p["url"] for p in merged), "mergedAt": max((p["mergedAt"] or "" for p in merged)) or None}
    return pr, (local[0] if local else None)


def default_head(root):
    """(branch, commit) of the default branch: origin's when there is one, else the local branch."""
    code, ref, _ = git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    branch = ref.split("/", 1)[1] if code == 0 and "/" in ref else None
    for candidate in ([f"origin/{branch}", branch] if branch else []) + ["origin/main", "main", "origin/master", "master"]:
        code, sha, _ = git(root, "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}")
        if code == 0 and sha:
            return candidate, sha
    raise Refused("no default branch found (origin/HEAD, main or master)")


def holds_merge(root, head_name, head, merge):
    if merge and git(root, "merge-base", "--is-ancestor", merge, head)[0] != 0:
        raise Refused(f"{head_name} at {head[:9]} doesn't hold the merge commit {merge[:9]}: fetch the default branch "
                      "first")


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


def ci_checks(root, merge, head_name, head):
    """CI on the merge commit and on the default branch's head; one `CI` row, `listed`, when the repo has no CI:
    neither commit has a run and the head holds no GitHub Actions workflow (`.github/workflows/*.yml`), so a repo
    without CI isn't two inconclusive checks and two queue rows on every observe."""
    checks = ([ci_check(root, "CI on the merge commit", merge)] if merge else []) + [ci_check(root, f"CI on {head_name}", head)]
    if not all(c["evidence"].startswith("no CI run on ") for c in checks):
        return checks
    code, out, _ = git(root, "ls-tree", "--name-only", head, ".github/workflows/")
    if code != 0 or any(re.search(r"\.ya?ml$", n, re.I) for n in out.splitlines()):
        return checks
    return [{"check": "CI", "result": "listed",
             "evidence": f"no CI: no GitHub Actions workflow at {head_name} {head[:9]} and no run on "
                         + (f"the merge commit {merge[:9]} or " if merge else "") + "the head"}]


NOT_FOUND = (127, 9009)  # the shell's "command not found"; cmd.exe's "is not recognized"


def test_checks(root, feature, where, head, merge, timeout):
    import verify  # noqa: PLC0415  (sibling script: the acceptance-test table and its command runner)
    if merge:  # the commands as merged, never as the owner's checkout has them now
        code, change, err = git(root, "show", f"{merge}:{where['change']}")
        if code != 0:
            return [{"check": "acceptance tests", "result": "inconclusive",
                     "evidence": f"no {where['change']} at the merge commit {merge[:9]}: {err}"}]
    else:
        return [{"check": "acceptance tests", "result": "inconclusive",
                 "evidence": "no merge commit in this repo to read the acceptance tests from"}]
    rows = verify.test_rows(verify.acceptance_map(change)) or []
    if not rows:
        return [{"check": "acceptance tests", "result": "inconclusive", "evidence": f"no table in {where['change']}"}]
    checks = [{"check": r["ac"], "result": "listed", "evidence": f"manual: {r['run']}"} for r in rows if r["manual"]]
    runnable = [r for r in rows if not r["manual"]]
    if not runnable:
        return checks
    private = tempfile.mkdtemp(prefix="sdlc-observe-")  # mode 0700: no other user can put a folder there first
    tmp = os.path.join(private, "wt")  # git makes this one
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
            elif code in NOT_FOUND:  # a tool this machine lacks says nothing about the feature
                tail = out.strip().splitlines()[-1][:200] if out.strip() else ""
                checks.append({"check": r["ac"], "result": "inconclusive",
                               "evidence": f"`{r['run']}` can't run here (exit {code}: {tail})"})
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
    finally:  # only this worktree: never a prune, which would drop the owner's other worktrees' records
        git(root, "worktree", "remove", "--force", tmp)
        shutil.rmtree(private, ignore_errors=True)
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
        try:
            events = gh_json(root, "api", f"repos/{{owner}}/{{repo}}/issues/{m.group(1)}/events?per_page=100")
        except Refused as e:
            return {"check": name, "result": "inconclusive", "evidence": f"open; its events couldn't be read: {e}{note}"}
        reopened = [e for e in events if isinstance(e, dict) and e.get("event") == "reopened" and merged_at
                    and str(e.get("created_at") or "") > merged_at] if isinstance(events, list) else []
        if reopened:
            return {"check": name, "result": "regressed",
                    "evidence": f"reopened {reopened[-1].get('created_at')}, after the merge{note}"}
        return {"check": name, "result": "inconclusive", "evidence": f"open, not closed since the merge{note}"}
    return {"check": name, "result": "pass", "evidence": f"{str(issue.get('state', '')).lower() or 'closed'}{note}"}


def verdict(checks):
    results = {c["result"] for c in checks}
    return "regressed" if "regressed" in results else "inconclusive" if "inconclusive" in results else "holds"


def write_report(root, where, feature, pr, merge, head_name, head, checks, result, signals):
    findings = [c for c in checks if c["result"] in ("regressed", "inconclusive")]
    lines = [f"# Observe: {feature}", "", f"Verdict: {result}", "",
             f"PR {pr.get('url')} merged {pr.get('mergedAt') or ''} as {merge[:9] if merge else '(not in this repo)'}; "
             f"checked against {head_name} at {head[:9]}.", "", "| Check | Result | Evidence |", "|---|---|---|"]
    lines += [f"| {c['check']} | {c['result']} | {c['evidence'].replace('|', '/')} |" for c in checks]
    if signals:
        lines += ["", "Outside signals to read (config `observe.signals`): " + ", ".join(signals)]
    lines += ["", "## Findings", ""]
    lines += [f"- observe:{feature}#{n} {c['check']}: {c['evidence']}" for n, c in enumerate(findings, 1)] or ["- none"]
    rel = where["work"].rstrip("/") + "/observe.md"
    if intake.through_link(root, rel):
        raise Refused(f"{rel} is a link, or under one")
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)  # an S feature has no work folder until now
    state_py.write_atomic(path, "\n".join(lines) + "\n")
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
    holds_merge(root, head_name, head, merge)
    import sdlc_scopes  # noqa: PLC0415
    budget = timeout or sdlc_scopes.review_budget(sdlc_scopes.gate_root(root) or root)
    checks = ci_checks(root, merge, head_name, head)
    checks += test_checks(root, feature, where, head, merge, budget)
    checks += [c for c in (release_check(root, where), issue_check(root, feature, pr.get("mergedAt"))) if c]
    checks = [{**c, "check": one_line(c["check"], 120), "evidence": one_line(c["evidence"])} for c in checks]
    signals, dropped = configured_signals(root)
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
            "signals": signals, **({"signals_dropped": dropped} if dropped else {}),
            **({"log_error": logged} if logged else {})}


def configured_signals(root):
    """(ids, dropped) of config `observe.signals`: repo config is untrusted, so an entry counts only as a service id
    (`sentry`, `datadog-logs`), never as text the command reads as an instruction."""
    cfg = intake.config(root)
    signals = cfg.get("observe", {}).get("signals") if isinstance(cfg.get("observe"), dict) else None
    signals = signals if isinstance(signals, list) else []
    ok = [s for s in signals if isinstance(s, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", s)]
    return ok, len(signals) - len(ok)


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
