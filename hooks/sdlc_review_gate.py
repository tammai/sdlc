"""sdlc gate for the commit security review: once per review-ready diff while a feature is active.

The vendored commit review (security_reminder_hook.py) reviews every commit with the top tier. Under the sdlc
workflow a feature's build commits (before Stage 3) are work in progress: reviewing each one costs a top-tier
call per task commit and re-reviews code the next commit changes. So, while exactly one feature is active and
its `Base:` is an ancestor of HEAD (a state file from another branch never holds back unrelated work):
  - before Stage 3, a commit is deferred: not reviewed and not recorded as reviewed;
  - from Stage 3 on, the commit is reviewed together with every unreviewed commit since `Base:`, as one net diff
    from `Base:` (`range`), so every hunk of every commit, side branches included, is in what's reviewed;
  - but only a security-touched change gets that model review (`Risk: high`, or the change since `Base:` touches
    `areas.sensitive` or `areas.migrations` of .sdlc/config.json, else the plugin's defaults); any other is `skip`:
    recorded as reviewed with no model call, so a later review doesn't widen over it.
The state file is writable by the agent the review checks, so deferral is bounded: never for a commit that
touches the hooks, the agents' instructions or config, or sdlc's state and config (paths read NUL-separated, every
parent of a merge, both sides of a rename), and not once MAX_DEFER commits are unreviewed, counted from where the
branch left the default branch (a point `Base:` can't move; on the default branch itself nothing is deferred); the
review then widens. The widened diff starts at
`Base:` only when every commit it covers descends from it, else at that branch point. MAX_WIDEN or more unreviewed
commits: no widening (the push review still sees them).
The commit that takes a feature from active to done (Ship's, which carries `Status: done`) counts as that feature's,
as does one that adds the state file already done (track S commits nothing before Ship).
With no active feature the commit gets no model review and isn't recorded as reviewed (`off`), so the push review
still covers it; review_wanted() tells the Stop review the same (ADR 0019); SDLC_SECURITY_REVIEW=always restores the review outside the flow.
Anything else, or any error: the commits are reviewed exactly as given. The push review is untouched.
"""
import json
import os
import re

import globmatch  # sibling module: committed globs matched in bounded time
import sdlc_layout  # sibling module: where feature state lives

MAX_DEFER = 10
MAX_WIDEN = 30
_STEERING = r"\.claude/|\.github/|hooks/|\.codex/|\.cursor/|\.agents/|AGENTS\.md$|CLAUDE\.md$|\.mcp\.json$"
NEVER_DEFER = re.compile(rf"^({_STEERING}|\.sdlc/(config\.json|state/))")
# Always reviewed, even when not security-touched: what steers the agent or this gate. Not .sdlc/state/: every Ship
# and slice commit carries it, and the trust anchor already reports the fields that matter (Risk, Track, Process)
NEVER_SKIP = re.compile(rf"^({_STEERING}|\.sdlc/config\.json$)")


def _git(root, *args):
    import gitq
    return gitq.text(root, *args, timeout=10)


def _finished_by(root, state, shas):
    """One of these commits is the one that took the feature from active to done (Ship's own commit), or, on track S,
    which commits nothing before Ship, the one that adds the state file already done."""
    for s in shas:
        out = _git(root, "show", "--format=", "--unified=0", s, "--", state) or ""
        removed = "\n".join(line[1:] for line in out.splitlines() if line.startswith("-"))
        added = "\n".join(line[1:] for line in out.splitlines() if line.startswith("+"))
        new = re.search(r"^new file mode", out, re.M) is not None
        if (new or sdlc_layout.is_active(removed)) and sdlc_layout.is_done(added):
            return True
    return False


_PATHS = {}  # (root, sha) -> the commit's paths: a commit never changes, and each check asks up to four times (CH-7)


def _commit_paths(root, sha):
    """The paths one commit changes (merges: against each parent), or None when git can't say; one `diff-tree` per
    commit per hook run. -z: unquoted names, so a folder with a non-ASCII or quoted character still matches."""
    key = (root, sha)
    if key not in _PATHS:
        out = _git(root, "diff-tree", "-r", "--no-commit-id", "--name-only", "-z", "--no-renames", "-m", "--root", sha)
        _PATHS[key] = None if out is None else [n for n in out.split("\0") if n]
    return _PATHS[key]


def _touched(root, shas):
    """The paths the given commits change: only a done feature whose state file is among them can be the one a
    commit finished, so the rest need no `git show`."""
    return {p for s in shas for p in (_commit_paths(root, s) or [])}


def _active_features(root, shas=()):
    """The 2.0 features still active, and one the given commits themselves finish: Ship commits `Status: done`
    with the change, and that commit is reviewed as the active feature's it closes."""
    found = []
    touched = _touched(root, shas) if shas else set()
    for f in sdlc_layout.features(root).values():
        try:
            with open(os.path.join(root, f["state"]), encoding="utf-8") as fh:
                text = fh.read()
        except OSError:
            continue
        if not sdlc_layout.PROCESS_RE.search(text):
            continue  # an older feature (no `Process: 3`) is migrated or finished on its own sdlc, not gated here
        if (sdlc_layout.is_active(text)
                or f["state"] in touched and sdlc_layout.is_done(text)
                and _finished_by(root, f["state"], shas)):
            found.append(text)
    return found


def _remote_default(repo, cache):
    """The remote's default branch as a ref (origin/HEAD, else origin/main, origin/master), or None; looked up once
    per check and kept in `cache` for its other features (never longer: a fetch during the session must count)."""
    if repo not in cache:
        cache[repo] = next((ref for ref in ("refs/remotes/origin/HEAD", "refs/remotes/origin/main",
                                            "refs/remotes/origin/master")
                            if _git(repo, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}")), None)
    return cache[repo]


def _reflog_tip(repo, branch):
    """A deleted branch's last tip as HEAD saw it: the old value of HEAD's newest `checkout: moving from <branch> to`
    entry, read from its own raw reflog line (so pruned neighbours don't matter); None when the reflog doesn't say
    (end review SG-L3: `gh pr merge --delete-branch`)."""
    path = _git(repo, "rev-parse", "--git-path", "logs/HEAD")
    if not path:
        return None
    import collections  # noqa: PLC0415
    import stat  # noqa: PLC0415
    full = path if os.path.isabs(path) else os.path.join(repo, path)
    try:  # a regular file only (a FIFO would block the hook, a link could be anything), and only its tail
        if not stat.S_ISREG(os.lstat(full).st_mode):
            return None
        with open(full, encoding="utf-8", errors="replace") as f:
            lines = [line.rstrip("\n") for line in collections.deque(f, 5000)]
    except OSError:
        return None
    for line in reversed(lines):
        head, _, message = line.partition("\t")
        if message.startswith(f"checkout: moving from {branch} to "):
            return head.split(" ", 1)[0] or None
    return None


def _merged(repo, branch, base, cache=None):
    """The feature's branch for this repo holds work past its base and is in the remote's default branch
    (_remote_default; never a local branch, which a plain `git merge` moves). A branch deleted here is judged by its
    last tip (_reflog_tip). No fetch: a stale remote ref only keeps the feature longer. Anything it can't tell:
    False."""
    tip = _git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{branch}^{{commit}}")
    pushed = None
    if not tip:
        last = _reflog_tip(repo, branch)
        tip = last and _git(repo, "rev-parse", "--verify", "-q", f"{last}^{{commit}}")
        # HEAD's reflog misses commits made in another worktree or moved without HEAD: the pushed branch, while the
        # remote still has it, must be merged too (security review S-1 of 2026-11-23-s-gate-ownership-leftovers)
        pushed = _git(repo, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}^{{commit}}")
    start = base and _git(repo, "rev-parse", "--verify", "-q", f"{base}^{{commit}}")
    if not tip or not start or tip == start or _git(repo, "merge-base", "--is-ancestor", start, tip) is None:
        return False  # at its base, the branch is trivially in the default branch: nothing merged yet
    ref = _remote_default(repo, {} if cache is None else cache)
    return bool(ref) and all(_git(repo, "merge-base", "--is-ancestor", t, ref) is not None for t in filter(None, (tip, pushed)))


def _workbench_feature(repo_root):
    """(member, text) for a repo cloned in a workbench. member: the folder above it is a workbench (a broken workbench
    config counts) whose workbench.json lists it, whatever the repo's own config says; text: the state of the one
    workbench feature that owns its commits, "" when unsure (several, or a manifest it can't read), None when none
    does. Not a member: (False, None). An active feature owns them, and one listing this repo wins over done ones; a
    done feature owns them on any branch, detached HEAD included, until its branch for this repo is merged into the
    remote's default branch (_merged): Ship sets `Status: done` before the app repos commit and a CI fix commits
    after the PR, and the state file (a recorded PR) and a checkout are the agent's to change, so neither ends it."""
    import sdlc_scopes  # noqa: PLC0415
    repo = os.path.abspath(repo_root)
    wb, name = os.path.dirname(repo), os.path.basename(repo)
    if not sdlc_scopes.guarded_workbench(wb):
        return False, None
    try:
        listed = {r["name"] for r in sdlc_scopes.manifest(wb)}
    except ValueError:
        listed = None
    if listed is not None and name not in listed:
        if not os.path.isfile(os.path.join(wb, sdlc_scopes.SEEDED_MARKER)):
            return False, None
        # a seeded workbench's unlisted folder: unsure, so reviewed. A scratch clone pays a review; telling it from a
        # repo dropped from the manifest needs a record the agent can't outrun (end review r2 of 2026-11-22-todo-lanes)
        return True, ""
    owners, remote = [], {}  # (text, active); the remote's default branch, looked up once (_remote_default)
    for f in sdlc_layout.features(wb).values():
        try:
            with open(os.path.join(wb, f["state"]), encoding="utf-8") as fh:
                text = fh.read()
        except OSError:
            continue
        if not sdlc_layout.PROCESS_RE.search(text):
            continue
        active = sdlc_layout.is_active(text)
        rec = sdlc_scopes.feature_repos(text).get(name) or {}
        shipping = (not active and bool(rec.get("branch")) and sdlc_layout.is_done(text)
                    and not _merged(repo, rec["branch"], rec.get("base"), remote))
        if active or shipping:
            owners.append((text, active))
    if listed is None:
        return True, ""
    mine = [o for o in owners if name in sdlc_scopes.feature_repos(o[0])]
    current = [t for t, active in mine if active]
    if len(current) == 1:
        # a done owner whose commits may still come (a CI fix on its branch) keeps its own Risk: high in force
        if any(re.search(r"^Risk:\s*high\b", t, re.M | re.I) for t, active in mine if not active):
            return True, ""
        return True, current[0]
    if len(mine) == 1:
        return True, mine[0][0]
    return True, ("" if mine or len(owners) > 1 else (owners[0][0] if owners else None))


def _always():
    return os.environ.get("SDLC_SECURITY_REVIEW", "").strip().lower() == "always"


def _touches_guarded_paths(root, shas, guard=NEVER_DEFER):
    for s in shas:
        files = _commit_paths(root, s)
        if files is None or any(guard.match(f) for f in files):
            return True
    return False


DEFAULT_AREAS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates", "project",
                             "config.defaults.json")


def _globs(text):
    try:
        areas = json.loads(text).get("areas") or {}
    except (ValueError, AttributeError):
        return None
    return [g for k in ("sensitive", "migrations") for g in (areas.get(k) or []) if isinstance(g, str)]


def _security_areas(root):
    """areas.sensitive and areas.migrations: the plugin's defaults plus whatever the project's config adds (a
    union: the config is agent-writable, so it can add areas, never remove one). None when the defaults can't be
    read: the caller then treats every change as security-touched."""
    try:
        with open(DEFAULT_AREAS, encoding="utf-8") as f:
            globs = _globs(f.read())
    except OSError:
        return None
    if not globs:
        return None
    import sdlc_scopes  # noqa: PLC0415  (a config linked out of the repo reads as absent)
    globs += _globs(sdlc_scopes.read_repo_text(root, ".sdlc/config.json") or "{}") or []
    # case-folded both sides: folding only adds matches; globmatch, so a committed glob can't stall the review
    return [globmatch.Glob(g.lower()) for g in globs]


def _names(root, *args):
    out = _git(root, *args, "-z", "--no-renames")
    return None if out is None else [n for n in out.split("\0") if n]


def _untracked(root):
    out = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    return None if out is None else [n for n in out.split("\0") if n]


def _security_touched(root, text, start, anchor, shas, worktree=False):
    """Risk: high, an uncommitted change to .sdlc/config.json, or a change since the branch point and Base: (and
    these commits; with worktree, uncommitted and untracked files too) that touches a sensitive or migration path.
    Anything it can't tell counts as touched."""
    if re.search(r"^Risk:\s*high\b", text, re.M | re.I):
        return True
    if _git(root, "diff", "--quiet", "HEAD", "--", ".sdlc/config.json") is None:
        return True  # edited and not committed: its areas aren't the ones a reviewer would see
    areas = _security_areas(root)
    lists = [_names(root, "diff", "--name-only", ref, "HEAD") for ref in {start, anchor} if ref]
    lists += [_commit_paths(root, s) for s in shas]
    if worktree:
        lists += [_names(root, "diff", "--name-only", "HEAD"), _untracked(root)]
    if areas is None or any(names is None for names in lists):
        return True
    names = {n.lower() for names in lists for n in names}  # src/Auth/ on a case-insensitive checkout too
    return any(rx.match(n) for n in names for rx in areas)


def _branch_point(root):
    """Where HEAD left the default branch, which no file in the repo can move; None on the default branch itself."""
    for ref in ("origin/HEAD", "origin/main", "origin/master", "main", "master"):
        point = _git(root, "merge-base", "HEAD", ref)
        if point:
            return None if point == _git(root, "rev-parse", "HEAD") else point
    return None


def _review_skipped(repo_root):
    """config's `skip` turns the feature reviews off: `security-review` among the accepted skips where the mode is set
    (sdlc_scopes.gate_root: an app repo's workbench, never the app repo's own config)."""
    import sdlc_scopes  # noqa: PLC0415
    return "security-review" in sdlc_scopes.skipped(sdlc_scopes.gate_root(repo_root))


def review_wanted(repo_root):
    """For the Stop review: True only when SDLC_SECURITY_REVIEW=always, or the one active feature's change (committed
    since Base:, uncommitted or untracked) is security-touched; in a workbench's app repo, the workbench feature that
    owns its commits, with the repo's own base. No active feature: False. Several active features, a
    state without Base:, or any error: True."""
    try:
        if _always():
            return True
        if _review_skipped(repo_root):  # the project chose to skip it (config `skip`): the push review still runs
            return False
        member, owner = _workbench_feature(repo_root)
        if member:  # a workbench's app repo: the workbench's feature decides, as for its commits (decide)
            if owner is None:
                return False
            if not owner:
                return True  # unsure which feature: review
            import sdlc_scopes  # noqa: PLC0415
            rec = sdlc_scopes.feature_repos(owner).get(os.path.basename(os.path.abspath(repo_root))) or {}
            start = _git(repo_root, "rev-parse", "--verify", "-q", rec["base"]) if rec.get("base") else None
            return not start or _security_touched(repo_root, owner, start, None, [], worktree=True)  # no base: review
        found = _active_features(repo_root)
        if not found:
            return False
        base = sdlc_layout.base_of(found[0])
        if len(found) > 1 or not base:
            return True
        start = _git(repo_root, "rev-parse", "--verify", "-q", base)
        return not start or _security_touched(repo_root, found[0], start, None, [], worktree=True)
    except Exception:
        return True


def decide(repo_root, shas, reviewed):
    """{defer, shas, own, range, active}. defer: review nothing now. shas: the commits this review covers (and
    marks reviewed), newest first; own: the commits that triggered it, the only ones to mark if the reviewer had to
    drop files from a widened diff. range: (from, to) for one net `git diff` when widened, else None. active: the
    gate applied, so an amend is reviewed whole, never as a delta. Never raises."""
    given = {"defer": False, "shas": list(shas), "own": list(shas), "range": None, "active": False}
    try:
        if not _always() and _review_skipped(repo_root):  # config `skip`: no commit review; the push review runs
            return {"defer": True, "off": True, "shas": [], "own": [], "range": None, "active": False}
        member, owner = _workbench_feature(repo_root)
        if member:  # a workbench's repo: its own state and config never decide (the agent can write them)
            if owner is None and not _always():
                return {"defer": True, "off": True, "shas": [], "own": [], "range": None, "active": False}
            # An app repo's commit, for the workbench's feature: never deferred (the app repo has no stage of its
            # own); judged by the feature's Risk and the app's own security areas, and reviewed when unsure
            full = [_git(repo_root, "rev-parse", "--verify", "-q", s) or s for s in shas]
            if owner and not _touches_guarded_paths(repo_root, full, NEVER_SKIP) \
                    and not _security_touched(repo_root, owner, None, None, full):
                return {"defer": False, "skip": True, "shas": full, "own": full, "range": None, "active": True}
            return {"defer": False, "shas": full, "own": full, "range": None, "active": True}
        full = [_git(repo_root, "rev-parse", "--verify", "-q", s) or s for s in shas]  # once: every lookup shares it
        found = _active_features(repo_root, full)
        if not _always() and not found:
            return {"defer": True, "off": True, "shas": [], "own": [], "range": None, "active": False}
        text = found[0] if len(found) == 1 else None
        stage = sdlc_layout.stage_of(text, exact=True)  # case-sensitive, as this gate always read it
        base = sdlc_layout.base_of(text)
        if stage is None or not base or _git(repo_root, "merge-base", "--is-ancestor", base, "HEAD") is None:
            return given
        start = _git(repo_root, "rev-parse", "--verify", "-q", base)
        point = _branch_point(repo_root)  # None on the default branch: nothing to count from, so never defer
        anchor = point or start
        if anchor != start and _git(repo_root, "merge-base", "--is-ancestor", anchor, start) is None:
            anchor = start  # Base: predates the branch point (a long-lived branch): count from Base:
        since = (_git(repo_root, "rev-list", f"{anchor}..HEAD") or "").split()
        unreviewed = [s for s in since if s not in reviewed]
        if (point and stage < sdlc_layout.REVIEW and len(unreviewed) < MAX_DEFER
                and not _touches_guarded_paths(repo_root, full)):
            return {"defer": True, "shas": [], "own": [], "range": None, "active": True}
        if (not _touches_guarded_paths(repo_root, full, NEVER_SKIP)
                and not _security_touched(repo_root, text, start, anchor, full)):
            # Not security-touched: no model review; marked reviewed so a later review doesn't widen over it
            return {"defer": False, "skip": True, "shas": full, "own": full, "range": None, "active": True}
        extra = [s for s in unreviewed if s not in full]
        if not extra or len(extra) >= MAX_WIDEN:
            return {"defer": False, "shas": full, "own": full, "range": None, "active": True}
        covered = all(_git(repo_root, "merge-base", "--is-ancestor", start, s) is not None for s in extra)
        return {"defer": False, "shas": full + extra, "own": full, "range": (start if covered else anchor, full[0]),
                "active": True}
    except Exception:
        return given
