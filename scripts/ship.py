#!/usr/bin/env python3
"""Ship's one command: everything before the commit, so Ship is a single shell call (ADR 0020).

Usage: ship.py [--root DIR] FEATURE [--message SUBJECT] [--review TEXT] [--note TEXT] [--waive-baseline] [--timeout S]
               [--json]
       ship.py [--root DIR] FEATURE --status
  1. `Owner:` must be `git config user.email`; someone else's is refused (the user decides a handover). Review's gate:
     the latest round of review reports (.sdlc/.work/findings/FEATURE/) must all end `VERDICT: PASS`, or the user
     waived that round (`waived round <N>`); refused otherwise.
  2. `--review TEXT`: when the change file has no `## Review` yet, appends one holding TEXT (an S change, or an M no
     review ran on); one written already is left as it is.
  3. The last passing verify.py run is reused when the code hasn't changed since (`verify.py status`); otherwise
     verify.py runs now, and a failure stops here with nothing moved, unless `--waive-baseline` and only the test
     step failed and every failing test its report names is listed in the baseline (config's `baseline`, else
     .sdlc/baseline.md, as CI's invariants.py reads it): the user's brownfield repo
     then ships past failures it already had. Output that doesn't name its failures (or names fewer than its summary
     counts) is refused, as is any failure the baseline doesn't list. The waived tests are written to the Gate log.
  4. On the default branch (and not on a branch named after the feature, which origin/HEAD can name on a repo whose
     first push was that branch), switches to a new branch named after the feature; one that exists already is
     refused. This comes before the state moves, so a refusal leaves the state file as it was.
  5. `state.py advance FEATURE 4 --gate pass --verified <head> <tree>` (from Build or Review; already at Stage 4 is
     fine), then
     `state.py set FEATURE Status done`, so the kept record says done. A feature started from a queue row (spec 14)
     gets that row set to `done: <feature>` in <docs>/queue.md; with no queue or no such row nothing more happens.
  6. Stages every changed and untracked file except .sdlc/.work/, state.py's control contract and what the tests
     leave behind (`__pycache__`, caches), and writes the commit message (SUBJECT, by default the change file's
     title, then `Record: <change>`, and `Closes #<n>` for a feature named for issue `gh-<n>`, so `gh pr create
     --fill` carries it into the PR body) to .sdlc/.work/commit-msg.txt.
  7. In a workbench, each repo the feature branched (`## Repos`) is checked to be on its feature branch, staged the
     same way, given its own message (.sdlc/.work/commit-msg-<repo>.txt) naming the change file, and a PR body
     (.sdlc/.work/pr-<repo>.md) linking the others; `repos` lists them with the workbench in merge order: workbench,
     then providers, then consumers (workbench.json `contract`). The caller commits each (`git -C <repo> commit -F
     <message>`), pushes, opens each PR with its body, and records it: `state.py pr FEATURE <repo> <url>`.
`--json` (#76): the success object gains `result: ready` and `problems: []`; a refusal is one JSON document,
  `{result: refused, feature, problems}`, each problem `{severity, code, message, fix?}` (verify's own when
  verify stopped it), instead of the `ship: …` line. Exit codes are the same.
`--status`: a workbench feature's recorded PRs (`## PRs`), each one's state from gh, a warning for each consumer
  merged before its provider (or an app before the workbench's contract PR), never a block; `done` only when every PR
  is merged. Always exit 0 once the state file is read.
The commit stays in the caller's command, where the commit's security review and the user's permission rules see
it: `ship.py … && git commit -F .sdlc/.work/commit-msg.txt && git push -u origin HEAD && gh pr create --fill`.
Exit 0 ready to commit, 1 refused or verify failed, 2 usage. Stdlib only, Python 3.9+.
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
sys.path.insert(0, HERE)
import sdlc_layout  # noqa: E402
import gitq  # noqa: E402  (hooks/: the one way to run git)
import sdlc_scopes  # noqa: E402  (a workbench: its repos, the feature's ## Repos and ## PRs, merge order)
import capabilities  # noqa: E402  (the living spec, #73: checked first, written after verify)
import problems as P  # noqa: E402  (a refusal's code and fix, for --json)
import verify  # noqa: E402  (status, the full run, and what the tests leave behind)
import scaffold  # noqa: E402  (a separated codebase's PR body names its verify plan)
import trust_anchor  # noqa: E402  (hooks/: which review reports failed, and the user's waiver of their round)

MESSAGE = os.path.join(".sdlc", ".work", "commit-msg.txt")
# state.py's control contract: runtime files, never committed, even where the repo's .gitignore misses them
CONTRACT = re.compile(r"^\.sdlc/state/[^/]+(\.json|\.events\.jsonl|\.commands/)")


class Refused(Exception):
    """Ship stopped before anything moved. `code` and `fix` are for --json (#76); `problems`, verify's own, when it
    stopped on them."""

    def __init__(self, message, code="ship_refused", fix=None, problems=()):
        super().__init__(message)
        self.code, self.fix, self.problems = code, fix, list(problems)

    def as_problems(self):
        own = P.problem(self.code, str(self).split("\n")[0] if self.problems else str(self), fix=self.fix)
        return [own] + self.problems


def git(root, *args, check=True):
    code, out, err = gitq.run(root, *args)
    if check and code:
        raise Refused(f"git {args[0]}: {(err or out).strip()}", "git_failed")
    return out


def field(text, name):
    m = re.search(rf"^{name}:[ \t]*(\S+)", text, re.M)
    return m.group(1) if m else None


def add_review(root, change, text):
    path = os.path.join(root, change)
    body = verify.read(path)
    if body is None:
        raise Refused(f"{change} not found", "change_file_missing")
    if re.search(r"^## Review\b", body, re.M):
        return False
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(body.rstrip("\n") + f"\n\n## Review\n\n{text}\n")
    return True


DEFAULT_BASELINE = sdlc_scopes.DEFAULT_BASELINE
configured_baseline = sdlc_scopes.configured_baseline


def in_repo(root, path):
    try:
        sdlc_scopes._inside(root, path)
        return True
    except (OSError, ValueError):  # ValueError: a NUL on a Python whose realpath raises it
        return False


def baseline_path(root):
    cfg, _ = sdlc_scopes.repo_config(root, missing=None)
    return configured_baseline(root, cfg)


def baseline_rows(text):
    """The Failing tests rows' Test cells (sdlc_scopes.baseline_tests)."""
    return [test for _, test in sdlc_scopes.baseline_tests(text)]


def baseline_failures(root, path, base=None):
    """(listed, problem): the failing tests the baseline at `path` lists, or a problem saying why none count.
    It is read only inside the repo, as a regular file (a FIFO can't stall Ship), undecodable bytes replaced (a file
    saved by hand). The trust anchor shows the user a failing test added to .sdlc/baseline.md, and nothing watches a
    baseline moved elsewhere, so config must name the same path at `base` as now (a move in the feature waives
    nothing, either way), and a moved file's tests count only as it listed them at `base`."""
    if sdlc_scopes.odd_name(path):
        return [], "config's `baseline` holds a control character: not read"
    if os.path.isabs(path) or path.startswith("//") or re.match(r"[A-Za-z]:", path) or path == ".." \
            or path.startswith("../"):
        return [], f"{path} leaves the repo: not read"
    m = re.match(r"`?([0-9a-f]{7,64})\b", (base or "").strip())
    commit = m and m.group(1)
    if commit and not git(root, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}", check=False).strip():
        if path != DEFAULT_BASELINE:  # the trust anchor watches the default: it needs no Base: to compare against
            return [], f"Base: {commit} isn't in this clone, so the baseline at Base: can't be checked (fetch it)"
        commit = None
    if commit:
        try:
            named = configured_baseline(root, json.loads(
                git(root, "show", f"{commit}:./.sdlc/config.json", check=False) or "{}"))
        except ValueError:
            named = DEFAULT_BASELINE
        if named != path:
            shown = "another path" if sdlc_scopes.odd_name(named) else named
            return [], (f"config's `baseline` named {shown} at Base: and names {path} now: nothing watches a baseline "
                        "moved during the feature, so ship the move on its own first")
    elif path != DEFAULT_BASELINE:
        return [], (f"Base: {base.strip()} isn't a commit id, so {path} (config's `baseline`) can't be checked as it "
                    "was at Base:" if (base or "").strip() and not sdlc_scopes.odd_name(base) else
                    f"{path} (config's `baseline`) counts only as it was at Base:, and the state file has no Base:")
    parts = path.split("/")  # git show at Base: reads a link as its target's name, and can't pass a folder link;
    if any(os.path.islink(os.path.join(root, *parts[:i])) for i in range(1, len(parts))):  # folders first: no call
        return [], f"{path} goes through a link: not read"  # follows a link on the way
    if os.path.islink(os.path.join(root, path)):
        return [], f"{path} is a link: not read"
    try:
        with sdlc_scopes.open_regular(sdlc_scopes._inside(root, path)) as f:
            listed = baseline_rows(f.buffer.read().decode("utf-8", "replace"))
    except FileNotFoundError:
        return [], f"{path} not found"
    except OSError as e:
        return [], str(e)
    if path == DEFAULT_BASELINE:
        return listed, None
    at_base = set(baseline_rows(git(root, "show", f"{commit}:./{path}", check=False)))
    return [t for t in listed if t in at_base], None


def verified(root, feature, timeout, waive_baseline=False, base=None):
    """(head, tree, waiver): waiver is a Gate log line when a failed run was let through on the baseline, else None."""
    st = verify.status(root, feature)
    if st["reuse"]:
        return st["head"], st["tree"], None
    last, notes = verify.full(root, feature, timeout, whole=True)
    if last["result"] == "pass":
        return last["head"], last["tree"], None
    where = baseline_path(root)
    listed, unread = baseline_failures(root, where, base)
    if where != DEFAULT_BASELINE:
        where += " as at Base:"
    if waive_baseline and not unread and not listed and where != DEFAULT_BASELINE:
        unread = f"{where} lists no failing tests"
    if waive_baseline and unread:
        problem = f"--waive-baseline refused: {unread}"
        raise Refused("verify failed:\n" + "\n".join(notes + last["failures"]) + "\n" + problem, "verify_failed",
                      problems=notes + last["failures"] + [P.problem("baseline_waiver_refused", problem)])
    # The workbench's baseline lists its own tests: an app repo's failure (`api: … test: exit`) is never waived by it
    apps = tuple(f"{name}: " for name, _ in verify.branched_repos(root, feature))
    if waive_baseline and listed and all(re.match(r"[^\n]*\btest: exit", f) and not (apps and f.startswith(apps))
                                         for f in last["failures"]):
        problem, waived = baseline_match(last, listed, where)
        if not problem:
            return last["head"], last["tree"], (f"Stage 4: baseline failures waived (listed in {where}): "
                                                + ", ".join(waived))
        raise Refused("verify failed:\n" + "\n".join(notes + last["failures"]) + "\n" + problem, "verify_failed",
                      problems=notes + last["failures"] + [P.problem("baseline_waiver_refused", problem)])
    waivable = listed and not (apps and any(f.startswith(apps) for f in last["failures"]))
    hint = (f"\nIf only the test step failed and every failure is in {where}, rerun with --waive-baseline."
            if waivable else "")
    if waive_baseline and waivable:
        # The flag was given but another step failed too: say what the waiver can't cover, and still name a failing
        # test the baseline doesn't list, so one fix round sees both (3.15.0 smoke test G)
        tests = [f for f in last["failures"] if re.match(r"[^\n]*\btest: exit", f)]
        unlisted = baseline_match(dict(last, failures=tests), listed, where)[0] if tests else None
        hint = (f"\n--waive-baseline covers only the test step's failures that {where} lists; fix the others "
                "first." + (f"\n{unlisted}" if unlisted else ""))
        waivable = False
    raise Refused("verify failed:\n" + "\n".join(notes + last["failures"]) + hint, "verify_failed",
                  fix="fix the failures and run ship.py again" + (", or rerun with --waive-baseline" if waivable else ""),
                  problems=notes + last["failures"])


# #56 P2: the failing tests each runner's report names, and the count its own summary gives
NAMED = (
    re.compile(r"^(?:FAILED|ERROR) ([^\s(]\S*)", re.M),  # pytest's short summary
    re.compile(r"^\s*● (?!Console$)(.+?)\s*$", re.M),  # jest
    re.compile(r"^\s*FAIL\s+(\S+ > .+?)\s*$", re.M),  # vitest
    re.compile(r"^not ok \d+ - (.+?)\s*$", re.M),  # node --test, TAP, top-level tests
    re.compile(r"^\s*✖ (?!failing tests:)(.+?)(?: \([\d.]+m?s\))?\s*$", re.M),  # node --test, spec reporter
)
COUNTED = (
    re.compile(r"^\s*Tests:?\s+(\d+) failed", re.M),  # jest, vitest
    re.compile(r"^[#ℹ] fail (\d+)\s*$", re.M),  # node --test
)
PYTEST_SUMMARY = re.compile(r"^[= ]*\d+ (?:failed|passed|errors?|skipped|deselected|xfailed|xpassed|warnings?)\b"
                            r".* in [\d.]+s\b", re.M)


def failing_tests(out):
    """([names], count): the failing tests named in a test run's output (pytest, unittest, jest, vitest, go test,
    node --test) and the count the runners' own summaries give (go has none: its `--- FAIL` lines are the count);
    count is None when no summary was found."""
    names, count = [], None

    def add(name):
        if name not in names:
            names.append(name)
    for pattern in NAMED:
        for m in pattern.finditer(out):
            add(m.group(1))
    for m in re.finditer(r"^(?:FAIL|ERROR): (\w+) \(([\w.]+)\)", out, re.M):  # unittest
        method, where = m.groups()
        add(where if where.endswith("." + method) else f"{where}.{method}")
    found = [int(n) for p in COUNTED for n in p.findall(out)]
    found += [int(n) for line in PYTEST_SUMMARY.findall(out) for n in re.findall(r"(\d+) (?:failed|errors?)\b", line)]
    found += [int(n) for m in re.finditer(r"^FAILED \(([^)]*)\)", out, re.M)
              for n in re.findall(r"(?:failures|errors)=(\d+)", m.group(1))]
    go = re.findall(r"^\s*--- FAIL: (\S+)", out, re.M)
    for name in go:
        add(name)
    if found or go:
        count = sum(found) + len(go)
    return names, count


def leaves(name):
    """A test's name and its shorter forms: the part after `::`, ` › `, ` > ` or a dotted name's last `.`, and a
    go subtest's parent."""
    name = name.replace("`", "")  # a baseline cell written as Markdown code (`file` › `name`) names the same test
    out = {name.strip()}
    for sep in ("::", " › ", " > "):
        if sep in name:
            out.add(name.rsplit(sep, 1)[1].strip())
    for n in list(out):
        if re.fullmatch(r"[\w.]+", n) and "." in n:
            out.add(n.rsplit(".", 1)[1])
        if re.match(r"Test\w*/", n):
            out.add(n.split("/", 1)[0])
    return out


# A failure in the test step that isn't a test (a coverage threshold): no baseline row can waive it. CI's
# invariants.py keeps the same pattern (parity-tested)
NON_TEST = re.compile(r"Required test coverage of [^\n]* not reached|coverage threshold for [^\n]* not met|"
                      r"ERROR: Coverage for [^\n]* does not meet", re.I)


def baseline_listed(name, listed):
    """A failing test's name is in the baseline: by its full name (`::`, ` › ` and ` > ` alike), or by a shorter form
    that matches exactly one listed test (a leaf matching two waives neither). CI's invariants.py keeps the same rule."""
    full = lambda n: re.sub(r"\s*(?:›|>)\s*", "::", n.replace("`", "").strip())  # noqa: E731
    if full(name) in {full(cell) for cell in listed}:
        return True
    return len([cell for cell in listed if leaves(name) & leaves(cell)]) == 1


def baseline_match(last, listed, where=".sdlc/baseline.md"):
    """(problem, None) when a failing test isn't in the baseline or the failures can't be named; else (None, names).
    Each failing test step's output (verify.json `last.test_output`) must name as many tests as its summary counts."""
    outputs = last.get("test_output") or {}
    names = []
    for failure in last["failures"]:
        step = failure.split(": exit", 1)[0]
        other = NON_TEST.search(outputs.get(step) or "")
        if other:
            return (f"--waive-baseline refused: {step} failed on something besides tests ({other.group(0)}), which "
                    "no baseline waives. Fix it, or lower the threshold with the user's OK"), None
        found, count = failing_tests(outputs.get(step) or "")
        if not found or count != len(found):
            counted = "no summary count" if count is None else f"its summary counts {count}"
            return (f"--waive-baseline refused: couldn't match the failing tests to {where}: {step} named "
                    f"{len(found)} failing test(s) and {counted}. Fix them, or, with the user's OK, rerun the tests "
                    "with a runner whose report names each failure"), None
        names += found
    unlisted = [n for n in names if not baseline_listed(n, listed)]
    if unlisted:
        return (f"--waive-baseline refused: failing tests not in {where}: {', '.join(unlisted)}. Fix them; "
                "adding one to the baseline needs the user's OK and a Deviations line"), None
    return None, names


def state_py(root, *args, ok=None):
    p = subprocess.run([sys.executable, os.path.join(HERE, "state.py"), "--root", root, *args], capture_output=True,
                       encoding="utf-8", errors="replace")
    if p.returncode and not (ok and ok in p.stdout):
        raise Refused(f"state.py {args[0]}: {p.stdout.strip()}", "state_refused")


def title(root, change):
    m = re.search(r"^#[ \t]+(.+?)\s*$", verify.read(os.path.join(root, change)) or "", re.M)
    return m.group(1) if m else None


def on_default_branch(root):
    current = git(root, "branch", "--show-current").strip()
    remote_head = git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False).strip()
    default = remote_head.split("/", 1)[1] if "/" in remote_head else None
    return current == default if default else current in ("main", "master")


def done_key(item):
    """A Definition of Done item compared by its words: spacing and case folded."""
    return " ".join(item.split()).casefold()


def commits(f):
    """Whether Ship commits this changed file (not its working files, the contract, or what a build generates)."""
    return bool(f) and not f.startswith(".sdlc/.work/") and not CONTRACT.search(f) and not verify.GENERATED.search(f)


def to_stage(root):
    return sorted(set(changed_since(root, "HEAD")))


def ship(root, feature, message, review=None, note=None, timeout=1800, waive_baseline=False):
    paths = sdlc_layout.paths(root, feature)
    state = verify.read(os.path.join(root, paths["state"]))
    if state is None:
        raise Refused(f"no state file for {feature}", "no_state_file")
    owner, me = field(state, "Owner"), git(root, "config", "user.email", check=False).strip()
    message = message or title(root, paths["change"]) or feature
    if owner and me and owner != me:
        raise Refused(f"Owner is {owner}, not {me}: ask the user before taking it over", "owner_differs",
                      fix="ask the user whether to take it over (state.py set <feature> Owner <you>)")
    check_reviews(root, feature, state)  # reads only, like every check before the state moves
    check_security(root, feature, state)
    check_done(root, paths["change"], field(state, "Base"), feature)  # reads only: a refusal writes nothing
    allowed = guarded_allowed(root, feature, field(state, "Base"))  # reads only, before anything moves
    evidence = ui_evidence(root, feature, paths, field(state, "Base"))  # likewise
    if review:
        add_review(root, paths["change"], review)
    # Every refusal comes before the state moves, so a refusal leaves the state file as it was
    repos = check_repos(root, state) if sdlc_scopes.is_workbench(root) else None
    living_spec(root, feature)
    head, tree, waiver = verified(root, feature, timeout, waive_baseline, field(state, "Base"))
    branch = None
    if git(root, "branch", "--show-current").strip() != feature and on_default_branch(root):
        if git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{feature}", check=False).strip():
            raise Refused(f"a branch named {feature} exists already: switch to it (or rename it) and run ship.py "
                          "again", "branch_exists", fix=f"git switch {feature}")
        branch = feature
        git(root, "switch", "-c", branch)
    written = living_spec(root, feature, write=True)
    if waiver:
        state_py(root, "log", feature, waiver)
    if allowed:  # the user's allows live in a gitignored store: the record keeps them (ADR 0032)
        state_py(root, "log", feature, "guarded changes allowed by the user: " + "; ".join(allowed))
    state_py(root, "advance", feature, "4", "--gate", "pass", "--verified", head, tree, *(["--note", note] if note else []),
          ok="already at Stage 4")
    state_py(root, "set", feature, "Status", "done")
    queued = queue_done(root, feature)  # spec 14: a queue item's row reads `done: <feature>`; none: nothing at all
    files = to_stage(root)
    if files:
        git(root, "add", "-A", "--", *files)
    sdlc_scopes.ensure_work_dir(root)  # the folder ignores itself, whoever makes it
    with open(os.path.join(root, MESSAGE), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{message}\n\nRecord: {paths['change']}\n" + (f"\nUI evidence:\n{evidence}\n" if evidence else "")
                + (f"\n{closes(feature)}\n" if closes(feature) else ""))
    out = {"ok": True, "head": head, "tree": tree, "branch": branch, "staged": files, "message": MESSAGE}
    if written:
        out["capabilities"] = written
    if queued:
        out["queue"] = queued
    if sdlc_scopes.is_workbench(root):
        out["repos"] = ship_repos(root, feature, paths["change"], message, files, branch, repos)
    return out


def check_reviews(root, feature, state):
    """Review's gate: every report of the latest round in .sdlc/.work/findings/<feature>/ ends `VERDICT: PASS`, or the
    user waived that round (`waived round <N>` in the state file), read as the trust anchor and the round cap read them.
    No reports: no review ran, nothing to check. At any stage: an S change reviews in Build."""
    failed = trust_anchor.failed_verdicts(root, feature)
    if failed and trust_anchor.waived(state, failed) and sdlc_scopes.profile(root) == "guided":
        check_guided_waiver(root, feature, state, failed)
    if failed and not trust_anchor.waived(state, failed):
        n = re.search(r"-r(\d+)\.md$", failed[0]).group(1)
        raise Refused(f"review round {n} hasn't passed: {', '.join(failed)} in .sdlc/.work/findings/{feature}/ "
                      "doesn't end `VERDICT: PASS`", "review_not_passed",
                      fix=f"fix the findings and review again, or ask the user (header `Review cap`); a waiver is "
                          f"theirs: state.py deviation {feature} \"waived round {n}: <ids> — <reason>\"")


def check_guided_waiver(root, feature, state, failed):
    """Guided profile (guided.md rule 6): when round 1's security review failed and the last round still fails, the
    findings left aren't waived as tickets: the part that carries them is cut."""
    first = trust_anchor.read(os.path.join(root, ".sdlc", ".work", "findings", feature, "security-r1.md")) or ""
    verdicts = re.findall(r"^\W*verdict:\W*(pass|fail)\b", first, re.M | re.I)
    n = int(re.search(r"-r(\d+)\.md$", failed[0]).group(1))
    cut = re.search(rf"^- .*\bwaived round {n}\b.*\bcut\b", state, re.M | re.I)
    if verdicts and verdicts[-1].lower() == "fail" and not cut:
        raise Refused(f"guided profile: round 1's security review failed and round {n} still fails, so what is left "
                      "can't ship as a ticket", "guided_security_not_cut",
                      fix="cut the part of the feature that carries the finding (flow: Cut scope), ship the rest and "
                          f"record it: state.py deviation {feature} \"waived round {n}: <ids> — cut\"")


SECURITY_REPORT = re.compile(r"security-r\d+\.md")
NO_SECURITY = re.compile(r"^- .*\bno security review\b", re.M | re.I)


def check_security(root, feature, state):
    """A security review that fires on what a script can read (Risk: high, a sensitive or migration path, added code
    that registers an endpoint, writes SQL, touches auth or calls a shell: security_signals.py) has its report in
    .sdlc/.work/findings/<feature>/ before Ship, on every track. Not with `security-review` skipped, and not when
    the user decided against one (a `no security review` deviation, agent-writable like `waived round`)."""
    import security_signals  # noqa: PLC0415  (sibling script)
    if "security-review" in sdlc_scopes.effective(sdlc_scopes.gate_root(root) or root)[1]:
        return
    if NO_SECURITY.search(state) and sdlc_scopes.profile(root) != "guided":
        return  # the guided profile never offers "no review": its user can't weigh one
    folder = os.path.join(root, ".sdlc", ".work", "findings", feature)
    try:
        if any(SECURITY_REPORT.fullmatch(f) for f in os.listdir(folder)):
            return
    except OSError:
        pass
    why = security_signals.fired(root, field(state, "Base"), (field(state, "Risk") or "").lower() == "high")
    if why:
        raise Refused(f"a security review fires and none ran: {why}", "security_review_owed",
                      fix=f"run it (review-brief.md's security section; report to .sdlc/.work/findings/{feature}/"
                          f"security-r1.md). Only the user decides against one: state.py deviation {feature} "
                          "\"no security review: <their reason>\"")


DONE_LINE = re.compile(r"^\s*[-*]\s*\[([ xX])\]\s*(.*?)\s*$")
DONE_FORMAT = "`- [x] <item> — <evidence>` (or `- [x] <item> — n/a: <reason>`)"


IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def ui_evidence(root, feature, paths, base):
    """With config's `guards.ui_evidence` on and a change touching `areas.ui` since base (ADR 0032): the evidence
    lines for the commit message, each screenshot in `<work>/ui/` or the change file's `## UI evidence` manual
    reasons; refused when there's neither, or when it can't be checked (fail closed). Otherwise None."""
    if "ui_evidence" not in sdlc_scopes.guards(sdlc_scopes.gate_root(root) or root):
        return None
    try:
        return _ui_evidence(root, feature, paths, base)
    except Refused as e:
        if e.code == "git_failed":  # git couldn't say what changed: the evidence wasn't checked (fail closed)
            raise Refused(f"UI evidence not checked: {e}", "ui_evidence_not_checked")
        raise
    except Exception as e:
        raise Refused(f"UI evidence not checked: {e}", "ui_evidence_not_checked")


def ui_globs(root):
    """The plugin's `areas.ui` globs plus any the repo's config adds: config is agent-writable, so it can add
    areas, never take one away (as the security areas)."""
    import scaffold  # noqa: PLC0415
    globs = list(scaffold.effective_config({}).get("areas", {}).get("ui", []))
    cfg, why = sdlc_scopes.repo_config(root, missing=None)
    if why and (sdlc_scopes.read_repo_text(root, sdlc_scopes.CONFIG) or "").strip() == "null":
        cfg, why = {}, None  # a `null` config adds no areas: the plugin's, as before (CR-6)
    if why:
        raise ValueError(why)
    if cfg is None:
        raise FileNotFoundError(f"{root}/.sdlc/config.json")  # as before: an app repo without one isn't checked
    areas = cfg.get("areas", {})
    own = areas.get("ui", []) if isinstance(areas, dict) else None
    if not isinstance(own, list) or not all(isinstance(g, str) for g in own):
        raise ValueError("config's areas.ui isn't a list of globs")
    return globs + [g for g in own if g not in globs]


def changed_since(repo, base):
    """Files changed in repo since base, committed or not, and untracked ones, as Ship would commit them."""
    tracked = git(repo, "diff", "-z", "--name-only", base).split("\0")
    untracked = git(repo, "ls-files", "-z", "--others", "--exclude-standard").split("\0")
    return [f for f in tracked + untracked if commits(f)]


def _ui_evidence(root, feature, paths, base):
    import globmatch  # noqa: PLC0415  (sibling hook: a hostile glob can't stall it)
    m = re.match(r"`?([0-9a-f]{4,40})`?$", (base or "").strip())
    repos = verify.branched_repos(root, feature)
    if not m and not repos:
        raise Refused("UI evidence not checked: the state file has no Base: commit", "ui_evidence_not_checked")
    globs = ui_globs(root)
    touched = any(globmatch.glob_match(g, f) for g in globs for f in (changed_since(root, m.group(1)) if m else []))
    code = sdlc_scopes.separated(root)
    for name, repo_base in repos:  # a workbench: each app repo's code, against the workbench's areas.ui (paths
        # prefixed with the repo's folder) and the app repo's own, which can add areas, never remove one; a separated
        # codebase has no config of its own, so the workbench's areas are all there are (ADR 0034)
        own = changed_since(os.path.join(root, name), repo_base)
        touched = touched or any(globmatch.glob_match(g, f"{name}/{f}") for g in globs for f in own) \
            or name != code and any(globmatch.glob_match(g, f) for g in ui_globs(os.path.join(root, name)) for f in own)
    if not touched:
        return None
    folder = os.path.join(root, paths["work"], "ui")
    real = os.path.realpath(folder)
    if os.path.lexists(folder) and (os.path.islink(folder) or not real.startswith(os.path.realpath(root) + os.sep)):
        raise Refused(f"UI evidence not checked: {paths['work']}ui is a link or lies outside the repo",
                      "ui_evidence_not_checked")
    shots = sorted(f for f in (os.listdir(folder) if os.path.isdir(folder) else []) if f.lower().endswith(IMAGES))
    change = verify.read(os.path.join(root, paths["change"])) or ""
    section = (re.search(r"^## UI evidence\s*$(.*?)(?=^## |\Z)", change, re.M | re.S) or [None, ""])[1]
    manual = [line.strip() for line in section.splitlines() if re.match(r"\s*[-*]\s*manual:\s*\S", line)]
    if not shots and not manual:
        raise Refused("UI evidence missing: this change touches areas.ui and config's guards.ui_evidence is on, but "
                      f"{paths['work']}ui/ holds no screenshot and the change file has no `## UI evidence` manual line",
                      "ui_evidence_missing",
                      fix=f"save before/after screenshots of each screen in ## UI mapping to {paths['work']}ui/, or add "
                          "`## UI evidence` to the change file with `- manual: <why none could be taken>`")
    rel = paths["work"].rstrip("/") + "/ui/"
    return "\n".join([f"- {rel}{s}" for s in shots] + manual)


def guarded_allowed(root, feature, base):
    """Labels of the guarded changes (ADR 0032) the user allowed for this feature, while a guard is on."""
    guards = [g for g in sdlc_scopes.guards(sdlc_scopes.gate_root(root) or root) if g in ("dependencies", "lint_config")]
    if not guards:
        return []
    import guarded_changes  # noqa: PLC0415  (sibling hook)
    m = re.match(r"`?([0-9a-f]{4,40})`?$", (base or "").strip())
    try:
        return guarded_changes.allowed_labels(root, m.group(1) if m else None, guards, feature,
                                              verify.branched_repos(root, feature))
    except Exception as e:  # fail closed, before anything moves
        raise Refused(f"guarded changes not checked: {e}", "guarded_not_checked")


def accepted_done(root, feature, base):
    """The Definition of Done the user last accepted for this feature: the list in the trust anchor's accepted
    commands record (`commands_ok`, written when the user replied to its notice), else the list at the feature's
    Base. None when neither holds one."""
    try:
        ok = (sdlc_scopes.read_record(root, ".sdlc/.work/trust-anchor.json").get(feature) or {}).get("commands_ok")
        if isinstance(ok, str):
            return json.loads(ok).get("done")
    except (OSError, ValueError, AttributeError):
        pass
    at_base = git(root, "show", f"{base}:./.sdlc/config.json", check=False) if base else ""
    try:
        return json.loads(at_base).get("done") if at_base.strip() else None
    except (ValueError, AttributeError):
        return None


def done_items(root, base, feature):
    """The Definition of Done this feature must meet: config's list now plus every item of the list the user last
    accepted (accepted_done), so an item can only leave the bar through the user's reply to the trust anchor.
    Refused when the current config can't give a valid list."""
    items, problem = sdlc_scopes.done_config(root)
    if problem:
        raise Refused(f"the Definition of Done in .sdlc/config.json isn't valid: {problem}", "definition_of_done_invalid",
                      fix="fix it with scaffold.py done (or /sdlc:setup done)")
    earlier = accepted_done(root, feature, base)
    have = {done_key(x) for x in items}
    held = []
    if isinstance(earlier, list) and earlier and sdlc_scopes.done_problem(earlier) is None:
        held = [x.strip() for x in earlier if done_key(x) not in have]
    return items + held, held


def check_done(root, change, base, feature):
    """The Definition of Done (done_items): each item ticked in the change file's `## Definition of Done` with real
    evidence after ` — ` (or `n/a: <reason>`); any ticked line for an item counts. Refused otherwise, naming what is
    open and the format."""
    items, held = done_items(root, base, feature)
    if not items:
        return
    text = verify.read(os.path.join(root, change)) or ""
    m = re.search(sdlc_scopes.DONE_HEADING + r"(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    lines = [(hit.group(1) != " ", done_key(hit.group(2))) for hit in map(DONE_LINE.match, (m.group(1) if m else "").splitlines())
             if hit]

    def met(item):
        key = done_key(item) + " — "
        for ticked, body in lines:
            if not ticked or not body.startswith(key):
                continue
            evidence = body[len(key):].strip()
            if not evidence or evidence in ("n/a", "n/a:") or re.fullmatch(r"(n/a:\s*)?<[^<>]*>", evidence):
                continue  # none, or the template's placeholder copied as is
            if evidence.startswith("n/a") and not re.match(r"n/a:\s*\S", evidence):
                continue
            return True
        return False

    open_items = [x for x in items if not met(x)]
    if open_items:
        kept = [x for x in open_items if x in held]
        why = (f" ({'; '.join(kept)}: from the list last accepted, which only the user's reply to the trust anchor "
               "changes)") if kept else ""
        raise Refused(f"the Definition of Done isn't met: {'; '.join(open_items)}{why}. Under `## Definition of Done` "
                      f"in {change}, tick each as {DONE_FORMAT}", "definition_of_done_open",
                      fix=f"in {change}, under `## Definition of Done`: {DONE_FORMAT}")


def living_spec(root, feature, write=False):
    """The living spec (#73), when config turns it on: checked before anything moves, written after verify, so the
    capability files are docs in Ship's own commit. The files written or deleted."""
    try:
        files, problems = (capabilities.merge if write else capabilities.plan)(root, feature)
    except ValueError as e:
        raise Refused(f"living_spec: {e}", "living_spec_folder_invalid")
    if problems:
        raise Refused("the change file's ## Capabilities can't be applied:\n" + "\n".join(problems),
                      "capabilities_invalid", fix=problems[0].fix, problems=problems)
    return sorted(files)


def check_repos(root, state):
    """A workbench feature's repos to ship, [(name, record)], checked before anything moves: the manifest reads,
    every branch line names a writable cloned repo (never another team's), each is on its feature branch, and every
    listed repo folder is gitignored in the workbench (else the workbench commit would take it in as a gitlink)."""
    try:
        kept, dropped = sdlc_scopes.branched_repos(root, state)
        listed = [r["name"] for r in sdlc_scopes.manifest(root)]
    except ValueError as e:
        raise Refused(str(e), "workbench_invalid")
    if dropped:
        raise Refused("; ".join(why for _, why in dropped) + ": sdlc doesn't stage or commit there. Fix workbench.json "
                      "or the state file's ## Repos line, then run ship.py again", "repo_not_writable")
    for name in listed:
        ignored = gitq.run(root, "check-ignore", "-q", f"{name}/")[0]
        if os.path.isdir(os.path.join(root, name)) and ignored != 0:
            raise Refused(f"{name}/ isn't gitignored in the workbench, so its commit would take the repo in: add "
                          f"/{name}/ to .gitignore (scaffold.py workbench add does) and run ship.py again", "repo_not_ignored")
    # Any other git repo inside the workbench that git would stage (listed or not) goes in as a gitlink too
    for entry in git(root, "ls-files", "-z", "--others", "--exclude-standard").split("\0"):
        if entry.endswith("/") and os.path.exists(os.path.join(root, entry, ".git")):
            raise Refused(f"{entry} is a git repo inside the workbench that isn't gitignored, so the workbench commit "
                          f"would take it in: list it (scaffold.py workbench add) or add /{entry} to .gitignore, then "
                          "run ship.py again", "nested_repo_not_ignored")
    for name, rec in kept:
        current = git(os.path.join(root, name), "branch", "--show-current").strip()
        if current != rec["branch"]:
            raise Refused(f"{name} is on {current or 'a detached HEAD'}, not the feature's branch {rec['branch']}: "
                          f"switch it back (git -C {shlex.quote(name)} switch {shlex.quote(rec['branch'])}) and run "
                          "ship.py again", "repo_off_branch",
                          fix=f"git -C {shlex.quote(name)} switch {shlex.quote(rec['branch'])}")
    code = sdlc_scopes.separated(root)
    for name, rec in kept:
        if name != code:
            continue
        # The codebase keeps nothing from sdlc (ADR 0034): what the feature changed there, committed or not
        owned = sorted(f for f in codebase_files(os.path.join(root, name), rec["base"]) if sdlc_scopes.plugin_owned(f))
        if owned:
            raise Refused(f"{name} is a separated codebase, but the feature's changes there include plugin files: "
                          f"{', '.join(owned)}. sdlc's files live in the workbench: remove them from {name}/ (and "
                          "from its commits), then run ship.py again", "plugin_files_in_codebase")
    return kept


def codebase_files(repo, base):
    """What the codebase will hold that the feature added or changed since base, committed or not, and untracked
    files: deletions are cleanups, and nothing is filtered out (a committed `.sdlc/.work/` file ships too)."""
    tracked = git(repo, "diff", "-z", "--name-only", "--diff-filter=d", base).split("\0")
    untracked = git(repo, "ls-files", "-z", "--others", "--exclude-standard").split("\0")
    return {f for f in tracked + untracked if f}


def closes(feature):
    """`Closes #<n>` for a feature named for GitHub issue <n> (`gh-<n>`, read as observe.py reads it), so merging its
    PR closes the issue and observe can pass it (gh-244); None for any other feature."""
    m = re.search(r"(?<![a-z0-9])gh-(\d+)(?![0-9])", feature)
    return f"Closes #{m.group(1)}" if m else None


def neutral_body(root, change, message, name):
    """A separated codebase's PR body: the title, the change's acceptance criteria without their ids, and the
    commands its verify plan ran (relative to the codebase); nothing of sdlc, the workbench or the record."""
    text = verify.read(os.path.join(root, change)) or ""
    criteria = [re.sub(r"^\s*[-*]\s+(?:\*\*)?AC-\d+(?:\*\*)?\s*(?:→[^:]*:)?\s*", "- ", line)
                for line in (verify.section(text, "Acceptance criteria") or "").splitlines()
                if re.match(r"^\s*[-*]\s+(?:\*\*)?AC-\d+", line)]
    cfg, _ = sdlc_scopes.repo_config(root)
    steps = []
    for step in scaffold.verify_plan(cfg or {})["verify"]:
        where = step["cwd"][len(name) + 1:] if step["cwd"].startswith(name + "/") else "." if step["cwd"] == name \
            else step["cwd"]
        steps.append(f"- `{step['run']}`" + (f" (in `{where}`)" if where and where != "." else ""))
    return (f"{message}\n\n## What changed\n\n" + ("\n".join(criteria) or "- see the commits") +
            "\n\n## How it was verified\n\n" + ("\n".join(steps) or "- the tests named above") + "\n")


def ship_repos(root, feature, change, message, workbench_files, workbench_branch, repos):
    """A workbench feature: each repo it branched (check_repos), staged on its feature branch with its own commit
    message naming the change file, and a PR body linking the others; listed with the workbench in merge order."""
    urls = {r["name"]: r["url"] for r in sdlc_scopes.manifest(root)}
    code = sdlc_scopes.separated(root)
    work = os.path.join(root, ".sdlc", ".work")
    branch_now = workbench_branch or git(root, "branch", "--show-current").strip()
    entries = {sdlc_scopes.WORKBENCH_SCOPE: {
        "name": sdlc_scopes.WORKBENCH_SCOPE, "path": root, "branch": branch_now, "staged": workbench_files,
        "message": os.path.join(root, MESSAGE),
        "url": git(root, "remote", "get-url", "origin", check=False).strip() or None}}
    for name, rec in repos:
        repo = os.path.join(root, name)
        files = to_stage(repo)
        ahead = git(repo, "rev-list", "--count", f"{rec['base']}..HEAD", check=False).strip()
        if not files and ahead in ("", "0"):
            continue  # branched but never changed: no commit, no PR
        if files:
            git(repo, "add", "-A", "--", *files)
        msg = os.path.join(work, f"commit-msg-{name}.txt")
        with open(msg, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"{message}\n" if name == code  # a separated codebase: the subject alone (ADR 0034)
                    else f"{message}\n\nRecord: {change} in the workbench ({os.path.basename(root)})\n")
        entries[name] = {"name": name, "path": repo, "branch": rec["branch"], "staged": files, "message": msg,
                         "url": urls.get(name)}
    order = sdlc_scopes.merge_order(root, list(entries))
    plan = [f"{i}. {n}" for i, n in enumerate(order, 1)]
    out = []
    for name in order:
        e = entries[name]
        others = [f"- {n}: {entries[n]['url'] or '(no remote)'} (branch `{entries[n]['branch']}`)"
                  for n in order if n != name]
        body = os.path.join(work, f"pr-{'workbench' if name == sdlc_scopes.WORKBENCH_SCOPE else name}.md")
        with open(body, "w", encoding="utf-8", newline="\n") as f:
            f.write(neutral_body(root, change, message, name) if name == code else
                    f"{message}\n\nOne sdlc feature across repos: `{feature}`, recorded in the workbench "
                    f"(`{change}`).\n\nMerge order:\n" + "\n".join(plan) + "\n\nThe other PRs of this feature:\n"
                    + ("\n".join(others) or "- none") + "\n"
                    + (f"\n{closes(feature)}\n" if name == sdlc_scopes.WORKBENCH_SCOPE and closes(feature) else ""))
        out.append({**e, "pr_body": body,
                    "record": f"state.py pr {feature} \"{name}\" <url> (after gh pr create in {e['path']})"})
    return out


def queue_done(root, feature):
    """The queue row `intake.done` marked (`Q-002`, or `Q-002 not marked: <why>`), or None when there is no queue or
    no row for the feature: then Ship's output and files are as they were before the queue existed."""
    import intake  # noqa: PLC0415  (sibling script: the queue's one writer)
    if not os.path.lexists(os.path.join(root, intake.queue_rel(root))):
        return None
    try:
        return intake.done(root, feature)["id"]
    except Exception as e:  # a broken queue never stops a ship; it is said, not hidden
        return f"queue row not marked done: {e}"


def pr_state(url, cwd):
    """(state, mergedAt, error) of a PR from gh (SDLC_GH: the gh command line to use instead, for tests), run in the
    repo's own folder so a bare number names that repo's PR; the URL goes after `--`, never read as an option."""
    gh = shlex.split(os.environ.get("SDLC_GH") or "gh", posix=os.name != "nt")
    gh = [w.strip('"') for w in gh]
    try:
        p = subprocess.run(gh + ["pr", "view", "--json", "state,mergedAt", "--", url], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=60, cwd=cwd)
        data = json.loads(p.stdout) if p.returncode == 0 else None
        error = None if p.returncode == 0 else (p.stderr or p.stdout).strip()[-300:] or f"gh exit {p.returncode}"
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        data, error = None, str(e) or type(e).__name__
    if not isinstance(data, dict):
        return "UNKNOWN", None, error or "gh gave no PR state"
    return str(data.get("state") or "UNKNOWN").upper(), data.get("mergedAt"), None


def status(root, feature):
    """`--status`: each recorded PR's state in merge order, a warning per pair merged out of order (never a block),
    and `done` only when every PR is merged."""
    state = verify.read(os.path.join(root, sdlc_layout.paths(root, feature)["state"]))
    if state is None:
        raise Refused(f"no state file for {feature}", "no_state_file")
    prs = sdlc_scopes.feature_prs(state)
    if not prs:
        return {"done": False, "prs": [], "warnings": [],
                "note": f"no PRs recorded: after each gh pr create, run state.py pr {feature} <repo> <url>"}
    rows, errors = [], []
    for name in sdlc_scopes.merge_order(root, list(prs)):
        try:
            where = root if name == sdlc_scopes.WORKBENCH_SCOPE else sdlc_scopes.repo_dir(root, name)
            if not os.path.isdir(where) and not prs[name].isdigit():
                where = root  # a full URL names its repo itself
            st, merged, error = pr_state(prs[name], where) if os.path.isdir(where) else (
                "UNKNOWN", None, f"{name}/ isn't cloned, and a bare PR number needs its repo")
        except ValueError as e:
            st, merged, error = "UNKNOWN", None, str(e)
        rows.append({"repo": name, "url": prs[name], "state": st, "merged_at": merged if st == "MERGED" else None})
        if error:  # gh missing, signed out or rate-limited: said, never shown as "not merged yet"
            errors.append(f"{name}: couldn't read {prs[name]} with gh ({error})")
    warnings = []
    for i, early in enumerate(rows):
        for late in rows[i + 1:]:
            if not late["merged_at"] or not sdlc_scopes.must_follow(root, early["repo"], late["repo"]):
                continue
            if not early["merged_at"] or early["merged_at"] > late["merged_at"]:
                when = "is still open" if not early["merged_at"] else "merged after it"
                warnings.append(f"{late['repo']} merged before {early['repo']}, which {when}: the merge order is "
                                "workbench, then the provider, then its consumers")
    out = {"done": all(r["merged_at"] for r in rows), "prs": rows, "warnings": warnings}
    if errors:
        out["errors"] = errors
        out["note"] = "some PR states are unknown, so out-of-order merges among them can't be checked"
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("feature")
    ap.add_argument("--message")
    ap.add_argument("--review")
    ap.add_argument("--note")
    ap.add_argument("--waive-baseline", action="store_true",
                    help="ship past a failed test step when the baseline (config's `baseline`) lists failing tests")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--json", action="store_true",
                    help="a refusal as one JSON document too: result, then each problem's code, message and fix")
    ap.add_argument("--status", action="store_true",
                    help="a workbench feature: its PRs' states, warnings for out-of-order merges; never blocks")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.status:
        try:
            print(json.dumps(status(os.path.abspath(a.root), a.feature), ensure_ascii=False))
        except Refused as e:
            print(f"ship: {e}")
            return 1
        return 0
    try:
        out = ship(os.path.abspath(a.root), a.feature, a.message, a.review, a.note, a.timeout, a.waive_baseline)
    except Refused as e:
        if a.json:
            P.emit("refused", e.as_problems(), feature=a.feature)
        else:
            print(f"ship: {e}")
        return 1
    print(json.dumps({"result": "ready", **out, "problems": []} if a.json else out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
