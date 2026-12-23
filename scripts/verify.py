#!/usr/bin/env python3
"""One command that proves a feature: the project's verify plan, then every acceptance criterion against the test
change.md names for it (plan.md on a 1.x feature) (ADR 0013, 0020).

Usage: verify.py [--root DIR] [--feature NAME] [--timeout S] [--json] [red AC-nnn [AC-nnn ...] | status | trace]
  Runs the verify plan (lint, typecheck, build, storybook, test from .sdlc/config.json, per package; in a workbench also each
  repo the feature branched, from its own config in its folder, a failure naming the repo), then, for every `AC-nnn`
  in change.md: a row in its `## Acceptance tests` table (plan.md's on a 1.x feature), a `manual` row's reason, the
  test file, a recorded red run, and the row's Run command passing. Writes the result to .sdlc/.work/verify.json and
  exits 0 on pass, 1 on a failure, 2 when there's no feature to verify. On an old S fix with no record, the state
  file's `Repro: <test file> › <name> | <command>` line is AC-001. A plan without the table, and no Repro line, is an
  old plan: the AC checks are skipped and the plan is from sdlc 1.x. While a backlog part is `in progress`, an AC
  that only parts not started yet own (backlog.md's ACs column) waits, and so does a task whose ACs are all theirs:
  the run records them as `skipped` and can't be reused for Review; with no part in progress everything is checked. Then drift from the plan (the state file's
  `## Tasks` and `## Public Surface`; plan.md on 1.x): a changed file no task or acceptance test names, a task whose
  files didn't change: each needs a `## Deviations` line (`state.py deviation`) naming it, with What:, Why: and Effect:;
  an export or dependency the Public Surface doesn't list is declared there (`state.py surface`), never excused
  (`surface_undeclared`). A Base: git can't resolve, or HEAD doesn't descend
  from, fails drift unchecked (`base_missing`, `base_not_ancestor`, `drift_unchecked`). Then the test lock (spec 03 S4), wherever the red
  step wrote one: a test file locked at its red run that changed or was deleted fails the run, unless a
  `test-change <file> What: … Why: …` deviation names it and `red --at` ran its ACs with the file as it is now. An AC
  whose Run command exits 0 but prints a runner's "no tests ran" fails as not run. A failing test step's whole output
  (its last 1 MB) is kept in verify.json's `last.test_output`, for ship.py's baseline waiver.
`red AC-nnn [AC-nnn ...]`, run before those ACs' code is written: runs each AC's test and records it failing (exit 0),
  and, on an M or L feature or in a spec-backed repo (an rspec criteria.lock.json, config `spec_lock` or
  acceptance/manifest.json), locks each test file it ran (its sha256 under the state file's `## Test lock`). A test
  that passes, can't be
  found or can't run is refused (exit 1, and none of the named ACs is recorded): it would prove nothing.
`red --at <ref> AC-nnn …`: the ACs' test files as they are now, run in a temporary git worktree at `ref` (the
  feature's Base); each must fail there, which shows a changed test still fails without the feature.
Recorded acceptance tests (spec 03 S3): a row whose Test is a file in the repo's `acceptance/` bundle runs only when
  `acceptance/manifest.json` lists it `open` with its sha256; `contracts.py …` in its Run cell is the vendored
  runner. The first such row starts `accept.start` and waits for `accept.base_url` (.sdlc/config.json), the rows run
  with ACCEPT_BASE_URL set, and the build is stopped at the end. Recorded tests aren't locked: the manifest guards them.
`trace`: when an AC cites a spec (`AC-003 … prd.md §4.2` or `§FR-002`), checks that each cited ref is in that spec and
  that each `FR-nnn` the spec has is named by an AC or set aside in `## Out of scope`; exit 1 on a finding, 0 when it
  traces or no AC cites a spec. L's plan self-approval runs it; a full run prints the same findings as `trace:` notes
  (advisory, recorded in verify.json) and never fails on them.
A passing run prints the tree and HEAD that `state.py verified` takes.
`--json` (#76): one JSON document on stdout instead of the lines: `result` (a full run: pass or fail; red:
  recorded, refused; trace: traced, findings, none; error), the feature, and `problems`, each `{severity, code,
  message, target?, fix?}` (scripts/problems.py): `message` is the plain line unchanged, `code` is stable, `fix`
  one command or sentence. Exit codes are the same. `status` is JSON already.
Each run also writes the freshness hook's copy of itself (.sdlc/.work/verify-freshness.json).
`status`: JSON for Review. `reuse` is true only when the last run passed, the freshness hook's copy of it agrees
  (same tree, every red AC), and the code hasn't changed since; otherwise `reason` says why and Review reruns verify.
Stdlib only, Python 3.9+.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
sys.path.insert(0, HERE)
import backlog  # noqa: E402  (a backlog's parts: which ACs belong to parts not started yet)
import problems as P  # noqa: E402  (each problem's code and fix, for --json; the text stays as it was)
import diff_stats  # noqa: E402  (changed files and the Public Surface check, since the feature's Base)
import scaffold  # noqa: E402  (the verify plan and the shell that runs project commands)
import sdlc_layout  # noqa: E402
import spec_lock  # noqa: E402  (the criteria an rspec spec locked: spec-backed changes)
import state  # noqa: E402  (the state file: ## Test lock, ## Criteria)
import verify_freshness as vf  # noqa: E402  (worktree trees)

RECORD = os.path.join(".sdlc", ".work", "verify.json")
AC_ID = re.compile(r"\bAC-\d{3}\b")
TABLE_ROW = re.compile(r"^\s*\|\s*(AC-\d{3})\s*\|(.*?)\|(.*?)\|\s*$")
FR_ID = re.compile(r"\bFR-\d{3}\b")
# In an AC's text: a `<file>.md`, then the `§<ref>`s that follow it
SPEC_TOKEN = re.compile(r"(?P<file>[\w./-]+\.md)|§\s*(?P<ref>[\w.-]+)")
TASK_START = re.compile(r"^\s*(\d+)\.\s")
BACKTICKED = re.compile(r"`([^`]+)`")
GENERATED = diff_stats.GENERATED  # what the tests and tools leave behind: never drift (ship.py, scaffold.py read it here)


def section(text, heading):
    m = re.search(rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    return m.group(1) if m else None


def acceptance_map(plan_text):
    """Rows of a `## Acceptance tests` table, or None when the text has no such section."""
    body = section(plan_text, "Acceptance tests")
    if body is None:
        return None
    rows = []
    for line in body.splitlines():
        m = TABLE_ROW.match(line)
        if not m:
            continue
        test, run = m.group(2).strip(), m.group(3).strip()
        manual = test.lower() == "manual"
        departure = DEPARTURE_CELL.fullmatch(test.strip("`").strip())
        if departure:  # #68: sets the recorded test its Run cell names aside; a builder row beside it proves the AC
            rows.append({"ac": m.group(1), "test": test, "file": None, "run": run.strip("`").strip(), "manual": False,
                         "departure": departure.group(1)})
            continue
        rows.append({"ac": m.group(1), "test": test, "file": None if manual else test.split("›")[0].strip().strip("`").strip(),
                     "run": run if manual else run.strip("`").strip(), "manual": manual})
    return rows


def test_rows(rows):
    """The rows that name a test (or `manual`): every row but a departure's."""
    return [r for r in rows or [] if not r.get("departure")]


def spec_acs(spec_text):
    return list(dict.fromkeys(AC_ID.findall(spec_text)))


ac_entries = spec_lock.entries  # the one `## Acceptance criteria` entry parser (CH-6)


def spec_text(root, name):
    """The spec an AC cites, as repo-relative path or under the docs folder; None when missing or outside the repo
    (the path comes from the change file, so it never reads beyond the repo)."""
    base = os.path.realpath(root)
    for rel in (name, os.path.join(sdlc_layout.paths(root)["docs_dir"], name)):
        path = os.path.realpath(os.path.join(root, rel))
        if path.startswith(base + os.sep) and os.path.isfile(path):
            return read(path)
    return None


def has_ref(text, ref):
    """An `FR-nnn` id anywhere in the spec, or a heading numbered `ref` (§4.2 is not found under only a 4.2.1)."""
    if FR_ID.fullmatch(ref):
        return re.search(rf"\b{ref}\b", text) is not None
    return re.search(rf"^#{{1,6}}\s*(?:§\s*)?{re.escape(ref)}(?![\w-]|\.\d)", text, re.M) is not None


def trace(root, feature):
    """None when no AC cites a spec (`<file>.md §<ref>`); else the findings, empty when it traces: a cited ref the
    spec lacks, and an `FR-nnn` of a cited spec that no AC names and `## Out of scope` doesn't set aside."""
    change = docs(root, feature)[0]
    cited, covered, findings = {}, set(), []
    for ac, text in ac_entries(change).items():
        covered |= set(FR_ID.findall(text))
        file = None
        for m in SPEC_TOKEN.finditer(text):
            if m.group("file"):
                file = m.group("file")
            elif file:
                ref = m.group("ref").rstrip(".-")
                if file not in cited:
                    cited[file] = spec_text(root, file)
                if cited[file] is None or not has_ref(cited[file], ref):
                    findings.append(P.problem("trace_ref_missing", f"{ac}: {file} §{ref} is not in the spec",
                                              target=ac))
    if not cited:
        return None
    covered |= set(FR_ID.findall(section(change, "Out of scope") or ""))
    for file, text in cited.items():
        findings += [P.problem("trace_requirement_uncovered", f"{fr} ({file}) has no AC and isn't in ## Out of scope",
                               target=fr, fix=f"name {fr} in an AC, or set it aside in ## Out of scope")
                     for fr in dict.fromkeys(FR_ID.findall(text or "")) if fr not in covered]
    return findings


def spec_backed(root, feature):
    """Spec 03 S2. None when no AC cites a criterion and the state names no `Slice criteria:`; else the findings,
    each a failure: a cited ID the lock doesn't hold, one `state.py cite` didn't record at Define, a `stale criterion`
    whose lock hash changed since, and a slice criterion no AC cites and `## Out of scope` doesn't set aside with a
    reason."""
    change = docs(root, feature)[0]
    citations = spec_lock.cited(ac_entries(change))
    text = read(os.path.join(root, sdlc_layout.paths(root, feature)["state"])) or ""
    assigned = spec_lock.CRITERION_ID.findall((re.search(r"^Slice criteria:(.*)$", text, re.M) or [None, ""])[1])
    if not citations and not assigned:
        return None
    locked, findings = spec_lock.load(root)
    recorded = state.criteria_hashes(text)
    for ac, ids in citations.items():
        for cid in ids:
            entry = locked.get(cid)
            if entry is None:
                findings.append(f"{ac}: {cid} is not in the lock")
            elif spec_lock.criterion_line(root, entry) is None:
                findings.append(f"{cid}: its line isn't in {entry.get('file')} ({entry.get('spec')}), so nothing "
                                "shows or checks its text")
            elif cid not in recorded:
                findings.append(f"{ac}: {cid} wasn't recorded at Define (`state.py cite {feature} {cid}`)")
            elif recorded[cid] != entry.get("text_sha256"):
                findings.append(f"stale criterion: {cid} changed since Define: stop and ask about the amended text, "
                                f"then `state.py cite {feature} {cid}`")
    cited_ids = {cid for ids in citations.values() for cid in ids}
    aside = (section(change, "Out of scope") or "").splitlines()
    for cid in assigned:
        # Set aside: a line naming the ID with a reason, which is what's left without the list marker and the IDs
        if cid not in cited_ids and not any(
                cid in spec_lock.CRITERION_ID.findall(line)
                and re.search(r"\w", spec_lock.CRITERION_ID.sub("", re.sub(
                    r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?", "", line)))
                for line in aside):
            findings.append(f"{cid} is not covered: no AC cites it and ## Out of scope doesn't set it aside with a "
                            "reason")
    return findings


def run(cmd, cwd, timeout, env=None, tail=2000):
    sh = scaffold.shell()
    try:
        p = subprocess.run(sh + [cmd] if sh else cmd, shell=not sh, cwd=cwd, capture_output=True,
                           encoding="utf-8", errors="replace", timeout=timeout,
                           env={**os.environ, **env} if env else None)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s"
    return p.returncode, (p.stdout + p.stderr)[-tail:]


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def load_record(root):
    try:
        return json.loads(read(os.path.join(root, RECORD)) or "{}")
    except ValueError:
        return {}


def save_record(root, rec, *runs):
    """Writes verify.json, then the freshness hook's copy of the same run, so a run counts whatever spelling ran it
    (a subagent's `verify.py; git status` is one the hook doesn't match). A later hand edit to either still shows as
    "records disagree"."""
    path = os.path.join(root, RECORD)
    import sdlc_scopes  # noqa: PLC0415  (the folder ignores itself, whoever makes it)
    sdlc_scopes.ensure_work_dir(root)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=2)
    vf.record_verify(root, rec["feature"], list(runs))


def docs(root, feature):
    """(the human record's text, the plan's text, the plan's path): the change file and the state file, which holds
    the plan from Define on; spec.md and plan.md for a feature whose state file has no `## Tasks` (1.x)."""
    paths = sdlc_layout.paths(root, feature)
    folder = os.path.join(root, paths["intents"])
    human = read(os.path.join(root, paths["change"])) or read(os.path.join(folder, "spec.md")) or ""
    state_path = os.path.join(root, paths["state"])
    state = read(state_path) or ""
    if section(state, "Tasks") is not None:
        return human, state, state_path
    plan_path = os.path.join(folder, "plan.md")
    return human, read(plan_path) or "", plan_path


REPRO = re.compile(r"^Repro:\s*(.+?)\s*\|\s*(.+?)\s*$", re.M)


def acceptance(root, feature):
    """(AC ids, rows): from change.md and its `## Acceptance tests` table (plan.md's table on a 1.x feature), or, on
    an old S fix with no record, from the state file's `Repro: <test file> › <name> | <command>` line as AC-001.
    Rows are None for an old plan with none of them."""
    spec_text, plan_text, _ = docs(root, feature)
    rows = acceptance_map(spec_text)
    if rows is None:
        rows = acceptance_map(plan_text)
    if rows is not None:
        return spec_acs(spec_text), rows
    m = REPRO.search(read(os.path.join(root, sdlc_layout.paths(root, feature)["state"])) or "")
    if not m:
        return [], None
    row = acceptance_map(f"## Acceptance tests\n| AC-001 | {m.group(1)} | {m.group(2)} |\n")
    return ["AC-001"], row


def later_parts(root, feature):
    """{AC: part} for each AC that only parts not started yet (todo or blocked) own, while a part is in progress:
    that part can't have their tests yet. {} without a backlog or with no part in progress, so feature close, Ship
    and the time between parts check everything."""
    text = read(os.path.join(root, sdlc_layout.paths(root, feature)["work"], "backlog.md"))
    rows = backlog.slices(text) if text else []
    if not any(r["status"].startswith("in progress") for r in rows):
        return {}
    started = [r for r in rows if r["status"].startswith(("in progress", "done"))]
    owned = {ac for r in started for ac in backlog.ac_ids(r["acs"])}
    later = {}
    for r in rows:
        if r not in started:
            for ac in backlog.ac_ids(r["acs"]):
                if ac not in owned:
                    later.setdefault(ac, r["id"])
    return later


def covered(item, deviations):
    return any(item in line and all(re.search(rf"{part}:\s*[^·\s]", line) for part in ("What", "Why", "Effect"))
               for line in deviations.splitlines())


class DriftUnchecked(Exception):
    """git couldn't diff against the feature's Base: drift wasn't checked, which fails verify (fail closed). `problems`
    holds each reason (one per repo whose base can't be used); `problem` is the first."""

    def __init__(self, problems):
        self.problems = list(problems) if isinstance(problems, (list, tuple)) else [problems]
        self.problem = self.problems[0]
        super().__init__("; ".join(str(p) for p in self.problems))


def _git_check(repo, *args):
    """(exit code, git's error:/fatal: lines, stdout) of a read-only git check, bounded and never prompting (a partial
    clone's lazy fetch can't stall verify), in the C locale so its messages read the same everywhere. DriftUnchecked
    when git can't run or stalls."""
    import gitq  # noqa: PLC0415  (hooks/: the one way to run git)
    code, out, err = gitq.run(repo, *args, timeout=60,
                              env=dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C", LANGUAGE="C"))
    if code == -1:
        raise DriftUnchecked(P.problem("drift_unchecked", f"drift not checked: git can't run in {repo}: {err}",
                                       target="Base", fix="check that git runs here, then run verify again"))
    said = [line.strip() for line in err.splitlines() if line.strip().startswith(("error:", "fatal:"))]
    return code, "; ".join(said), out


def unresolved(repo, base):
    """Why git can't resolve `base` to a commit in `repo` (missing, ambiguous), or None."""
    code, said, _ = _git_check(repo, "rev-parse", "--verify", f"{base}^{{commit}}")
    return None if code == 0 else said or "not found"


def behind_head(repo, base):
    """Whether `base` is an ancestor of `repo`'s HEAD: after a rewritten history or a switch to another branch, a diff
    against it covers the wrong range. DriftUnchecked when git can't say."""
    code, said, _ = _git_check(repo, "merge-base", "--is-ancestor", base, "HEAD")
    if code in (0, 1):
        return code == 0
    raise DriftUnchecked(P.problem("drift_unchecked", f"drift not checked: git couldn't compare Base: {base} with "
                                   f"HEAD in {repo} ({said or f'exit {code}'})", target="Base",
                                   fix="check that git runs here and can read the repo, then run verify again"))


def shallow(repo):
    """Whether `repo` is a shallow clone, whose history can stop above a commit it holds."""
    return _git_check(repo, "rev-parse", "--is-shallow-repository")[2].strip() == "true"


def scan_errors(flags):
    """collect's flags for an app repo git failed to diff: drift there wasn't checked. A branch line sdlc leaves alone
    (`not scanned: <why>`) isn't one: repo_failures reports it, and the root's drift still counts."""
    return [f for f in flags if f.startswith("app repo ") and " not scanned (git failed): " in f]


def _check_base(repo, base, of, name, feature, branches):
    """DriftUnchecked when `base` can't be used in `repo`: missing from its clone, or no longer behind HEAD."""
    error = unresolved(repo, base)
    behind = not error and behind_head(repo, base)
    is_shallow = not behind and shallow(repo)
    cut = not error and is_shallow
    if error or cut:
        fetch = f"git -C {name} fetch --unshallow" if name else "git fetch --unshallow"
        fix = (f"fetch the commit and its history ({fetch}, or the branch that holds it)" if is_shallow
               else f"fetch it from the remote that holds it ({'git -C ' + name + ' ' if name else 'git '}fetch "
                    "<remote>); if no remote has it (a local commit a rewrite pruned), "
                    + (f"ask the user before correcting {name}'s base in the state file's ## Repos line" if name
                       else f"state.py set {feature} Base <the commit the branch now starts from> with a "
                            "Deviations line"))
        if error and "ambiguous" in error:
            fix = (f"ask the user to correct {name}'s base in the state file's ## Repos line to its full sha"
                   if name else f"state.py set {feature} Base <its full sha> with a Deviations line")
        raise DriftUnchecked(P.problem(
            "base_missing", f"Base: {base}{of} can't be resolved in {'its' if name else 'this'} clone ("
            f"{error or 'the shallow history stops above it'}), so drift can't be checked", target="Base",
            fix=fix))
    if not behind:
        switch = (f"git -C {name} switch {branches.get(name) or '<its branch>'}" if name
                  else "git switch <the feature's branch>")
        raise DriftUnchecked(P.problem(
            "base_not_ancestor", f"Base: {base}{of} isn't behind HEAD: another branch is checked out, or a rebase "
            "or reset rewrote the history since, so drift against it would cover the wrong range", target="Base",
            fix=(f"switch back to the feature's branch ({switch}); if the history was rewritten, ask the user "
                 f"before correcting {name}'s base in the state file's ## Repos line (the trust anchor doesn't "
                 "show that line), with a Deviations line" if name else
                 f"switch back to the feature's branch ({switch}); if the history was rewritten, "
                 f"state.py set {feature} Base <the commit the branch now starts from> with a Deviations line")))


def drift(root, feature, later=()):
    """[{item, kind, covered}] for what the change did that the plan didn't say, or None without a Base or a plan.
    A task whose ACs are all in `later` (parts not started yet) isn't expected to have changed its files."""
    spec_text, plan_text, plan_path = docs(root, feature)
    if not plan_text.strip():
        return None
    state = read(os.path.join(root, sdlc_layout.paths(root, feature)["state"])) or ""
    m = sdlc_layout.BASE_RE.search(state)
    if not m:
        return None
    branches = {n: r.get("branch") for n, r in _branched(root, feature)[0]}
    broken = []  # every repo's base checked before drift fails, so one run names them all
    for repo, base, of, name in [(root, m.group(1), "", None)] + [(os.path.join(root, n), b, f" of {n}", n)
                                                                 for n, b in branched_repos(root, feature)]:
        try:
            _check_base(repo, base, of, name, feature, branches)
        except DriftUnchecked as e:
            broken += e.problems
    if broken:
        raise DriftUnchecked(broken)
    try:
        facts = diff_stats.collect(root, m.group(1), [plan_path] if os.path.exists(plan_path) else [])
    except (RuntimeError, OSError) as e:  # git couldn't diff, or can't run: not checked, so it fails (fail closed)
        raise DriftUnchecked(P.problem("drift_unchecked", f"drift not checked: {e}", target="Base",
                                       fix="check that git runs here and can read the repo, then run verify again"))
    unscanned = scan_errors(facts.get("flags", []))
    if unscanned:  # collect skips an app repo git can't diff; drift can't pass on what it never saw
        raise DriftUnchecked(P.problem("drift_unchecked", "drift not checked: " + "; ".join(unscanned),
                                       target="Base", fix="check that git can read that repo, then run verify again"))
    docs_dir = sdlc_layout.docs_dir(root)
    in_repos = repo_changes(root, feature)  # a workbench: what the feature changed in each app repo
    every = set(facts["changed_files"]) | set(in_repos)
    app_files = set(in_repos)
    # One source for app-repo files (diff_stats lists branched repos' files too): in_repos, filtered the same way
    own = [f for f in facts["changed_files"] if f not in app_files and not f.startswith(".sdlc/")
           and not (docs_dir and f.startswith(docs_dir + "/"))]
    changed = [f for f in own + [f for f in in_repos if "/.sdlc/" not in f]
               if not f.lower().endswith(".md") and not GENERATED.search(f)]
    later_acs = set(later)
    tasks, task_acs, current = {}, {}, None
    for line in (section(plan_text, "Tasks") or "").splitlines():
        t = TASK_START.match(line)
        if t:
            current = t.group(1)
        if current:
            tasks.setdefault(current, set()).update(BACKTICKED.findall(line))
            task_acs.setdefault(current, set()).update(AC_ID.findall(line))
    # a workbench: a path written from inside a branched repo (`calc.py` for `api/calc.py`) names that repo's file too
    # (3.31.7 smoke test K4); a repo-prefixed path is the record's own form
    repos = [name for name, _ in branched_repos(root, feature)]
    tasks = {n: files | {f"{r}/{f}" for r in repos for f in files} for n, files in tasks.items()}
    named = set().union(*tasks.values()) if tasks else set()
    rows = acceptance_map(spec_text)  # sdlc 2.0: the table is change.md's; 1.x: plan.md's
    named |= {r["file"] for r in (rows if rows is not None else acceptance_map(plan_text)) or [] if r["file"]}
    items = [(f, "file") for f in changed if f not in named]
    # A task's files count against everything changed: a README-only task did its work
    items += [(f"task {n}", "task") for n, files in tasks.items()
              if any("/" in f or "." in f for f in files) and not files & every
              and not (task_acs.get(n) and task_acs[n] <= later_acs)]
    surface = facts.get("surface") or {}
    deviations = section(plan_text, "Deviations") or ""
    out = [{"item": i, "kind": k, "covered": covered(i, deviations)} for i, k in items]
    # an undeclared export or dependency is declared, never excused: S's code review fires on a Public Surface
    return out + [{"item": n, "kind": "surface", "surface": kind, "covered": False}
                  for kind, key in (("export", "undeclared_exports"), ("dependency", "undeclared_dependencies"))
                  for n in surface.get(key, [])]


_BRANCHED = {}


def _branched(root, feature):
    """([(name, record)], [why]) of the repos a workbench feature branched (its `## Repos`) that sdlc may act on, and
    why each other branch line is left alone (sdlc_scopes.branched_repos); elsewhere ([], [])."""
    import sdlc_scopes  # noqa: PLC0415
    if not sdlc_scopes.is_workbench(root):
        return [], []
    located = sdlc_layout.features(root).get(feature)
    text = read(os.path.join(root, located["state"])) if located else None
    key = (root, text)  # the same state text gives the same repos: resolved once per run, not 5-6 times (CH-12)
    if key not in _BRANCHED:
        try:
            kept, dropped = sdlc_scopes.branched_repos(root, text)
            _BRANCHED[key] = (kept, [why for _, why in dropped])
        except ValueError as e:
            _BRANCHED[key] = ([], [str(e)])
    kept, why = _BRANCHED[key]
    return list(kept), list(why)


def branched_repos(root, feature):
    """[(name, base)] of the repos a workbench feature branched that sdlc may act on; elsewhere []."""
    return [(n, r["base"]) for n, r in _branched(root, feature)[0]]


def repo_changes(root, feature):
    """Files changed in each branched repo since its base (committed, uncommitted, untracked), named from the
    workbench (`api/src/a.go`); a repo git can't read: none."""
    out = []
    for name, base in branched_repos(root, feature):
        repo = os.path.join(root, name)
        diff = diff_stats.git(repo, "diff", "-z", "--name-only", "--no-renames", base, check=False)
        new = diff_stats.git(repo, "ls-files", "-z", "--others", "--exclude-standard", check=False)
        out += sorted(f"{name}/{f}" for f in set((diff or "").split("\0")) | set((new or "").split("\0")) if f)
    return out


def repo_trees(root, feature):
    """{name: worktree tree} of each branched repo: what a verify run covered beyond the workbench's own tree."""
    return {name: vf.worktree_tree(os.path.join(root, name)) for name, _ in branched_repos(root, feature)}


def repo_failures(root, feature, timeout):
    """In a workbench: each repo the feature branched (its state's `## Repos`) runs its own verify plan, from its own
    .sdlc/config.json, in its folder; each failure starts with the repo's name. Elsewhere: []."""
    kept, dropped = _branched(root, feature)
    # A branch line sdlc may not act on (another team's repo, one not cloned) fails verify, and its commands never run
    failures = [why if why.startswith("not run:") else f"not run: {why}" for why in dropped]
    import sdlc_scopes  # noqa: PLC0415  (an app repo's config linked out of it reads as absent)
    code = sdlc_scopes.separated(root)
    for name, _ in kept:
        if name == code:
            continue  # a separated codebase's commands are the workbench config's: the main plan ran them in its folder
        repo = os.path.join(root, name)
        config, _ = sdlc_scopes.repo_config(repo, missing=None)
        if not isinstance(config, dict):
            failures.append(P.problem("repo_config_missing", f"{name}: no readable .sdlc/config.json (its small sdlc setup holds its commands)", target=name, fix=f"run /sdlc:setup in {name}"))
            continue
        try:
            steps = scaffold.verify_plan(config)["verify"]
        except ValueError as e:
            failures.append(P.problem("repo_verify_plan_invalid", f"{name}: {e}", target=name))
            continue
        for step in steps:
            code, out = run(step["run"], os.path.join(repo, step["cwd"]), timeout)
            if code:
                failures.append(P.problem("verify_step_failed", f"{name}: {step['scope'] or scaffold.ROOT_SCOPE} "
                                          f"{step['step']}: exit {code}\n{out[-500:]}", target=name))
    return failures


def full(root, feature, timeout=1800, whole=False):
    """The verify plan, every AC and drift. While a backlog part is in progress, the ACs and tasks of parts not
    started yet wait (recorded as `skipped`), unless `whole` (Ship)."""
    started = time.time()
    rec = load_record(root)
    if rec.get("feature") != feature:
        rec = {"feature": feature}
    failures, notes = [], []
    import sdlc_scopes  # noqa: PLC0415  (a config linked out of the repo is never read: verify fails instead)
    config, why = sdlc_scopes.repo_config(root)
    if why:
        failures.append(P.problem("config_unreadable", f"not run: {why}: fix it before verify can run its commands",
                                  target="config"))
        config = {}
    test_output = {}
    wrong = sdlc_scopes.codebase_problem(root, config)  # never a command in a folder config alone names (S-1)
    if wrong:
        failures.append(P.problem("codebase_invalid", wrong, target="config"))
    steps = [] if wrong else scaffold.verify_plan(config)["verify"]
    if not wrong and not why and not any(s["step"] == "test" for s in steps) and not branched_repos(root, feature):
        # a pass with no suite proves each AC's test and nothing around it: say so, every run
        notes.append(P.problem("no_test_command", "no test command in .sdlc/config.json (commands.test): the suite "
                               "wasn't run, only each AC's own test ran, so a regression elsewhere would not show",
                               fix="/sdlc:setup, or set commands.test", severity="warning"))
    for step in steps:
        name = f"{step['scope'] or scaffold.ROOT_SCOPE} {step['step']}"
        code, out = run(step["run"], os.path.join(root, step["cwd"]), timeout,
                        tail=TEST_OUTPUT if step["step"] == "test" else 2000)
        if code:
            failures.append(P.problem("verify_step_failed", f"{name}: exit {code}\n{out[-500:]}", target=name))
            if step["step"] == "test":  # ship.py's baseline waiver names the failing tests from it (#56 P2)
                test_output[name] = out
    failures += repo_failures(root, feature, timeout)
    acs, rows = acceptance(root, feature)
    later = {} if whole else later_parts(root, feature)
    skipped = [ac for ac in acs if ac in later]
    acs = [ac for ac in acs if ac not in later]
    if skipped:
        notes.append(P.problem("acs_in_later_parts", "not checked yet, later parts: " + ", ".join(
            f"{ac} ({later[ac]})" for ac in skipped), severity="info"))
    manual = []
    if rows is None:
        notes.append(P.problem("no_acceptance_tests", "no acceptance tests section: every 2.0 plan has one",
                               fix="add `## Acceptance tests` to the change file, one row per AC",
                               severity="warning"))
    else:
        by_ac = {r["ac"]: r for r in test_rows(rows)}
        set_aside = {}
        for r in rows:
            if r.get("departure"):
                set_aside.setdefault(r["ac"], []).append(r)
        ran, build = {}, Build(root)
        try:
            for ac in acs:
                failures += P.tag("departure_invalid", [p for p in (departure_check(root, d)
                                                                     for d in set_aside.get(ac, [])) if p])
                row = by_ac.get(ac)
                recorded = row and not row["manual"] and bundle_check(root, row)
                if not row:
                    failures.append(no_row(ac, ac in set_aside))
                elif row["manual"]:
                    if row["run"]:
                        manual.append(ac)
                    else:
                        failures.append(P.problem("manual_row_no_reason", f"{ac}: a manual row needs its reason in "
                                                  "the Run column", target=ac,
                                                  fix="write why no test can prove it in the Run cell"))
                elif not os.path.exists(os.path.join(root, row["file"])):
                    failures.append(file_missing(ac, row["file"], root))
                elif recorded and recorded[1]:
                    failures += P.tag("recorded_test_invalid", [recorded[1]])
                elif ac not in rec.get("red", {}):
                    failures.append(P.problem("red_not_recorded", f"{ac}: no red run recorded (run `verify.py red "
                                              f"{ac}` before writing its code)", target=ac, fix=f"verify.py red {ac}"))
                elif recorded and build.ensure():
                    failures.append(P.problem("acceptance_build_failed", f"{ac}: {build.error}", target=ac))
                else:
                    code, out = run_once(ran, resolve(row["run"]) if recorded else row["run"], root, timeout,
                                         build.env if recorded else None)
                    if code:
                        failures.append(P.problem("test_fails", f"{ac}: its test fails (exit {code})\n"
                                                  f"{out[-500:]}", target=ac))
                    elif NOT_FOUND.search(out) or recorded and "not run: " in out:  # a run of no tests (#56 P1)
                        failures.append(P.problem("test_did_not_run", f"{ac}: its test did not run (exit 0, the runner "
                                                  f"found no test): check the Test and Run cells\n{out[-500:]}",
                                                  target=ac, fix=CHECK_CELLS))
        finally:
            build.close()
    backed = spec_lock.spec_backed_repo(root)  # sdlc 3.5: cited criteria, in such a repo only
    failures += lock_failures(root, feature, rows or [], rec)  # whatever lock the red step wrote (#56 P3)
    failures += guarded_failures(root, feature)  # #92 part 3: what the user must allow first
    try:
        drifted = drift(root, feature, later)
    except DriftUnchecked as e:
        drifted = []
        failures += e.problems
    if drifted is None:
        notes.append(P.problem("drift_not_checked", "no plan (the state file's ## Tasks) or no Base:, so drift "
                               "wasn't checked", severity="warning"))
    for d in drifted or []:
        if d["kind"] == "surface":
            failures.append(P.problem("surface_undeclared", f"drift: {d['item']} is public surface the plan doesn't "
                                      "declare; a deviation can't cover it", target=d["item"],
                                      fix=f'state.py surface {feature} "{d["surface"]} {d["item"]} — AC-…"'))
        elif not d["covered"]:
            # a task: verify read before its code exists says the same thing, so the message names that case first
            what = (f"drift: {d['item']} changed none of the files it names (not built yet?) and has no Deviations "
                    "entry with What:, Why: and Effect:") if d["kind"] == "task" else \
                f"drift: {d['item']} has no Deviations entry with What:, Why: and Effect:"
            failures.append(P.problem("drift_unrecorded", what, target=d["item"],
                                      fix=f'state.py deviation {feature} "{d["item"]} What: … Why: … Effect: …"'))
    failures += P.tag("criterion_citation", (spec_backed(root, feature) if backed else None) or [])
    cited_count = len({c for ids in spec_lock.cited(ac_entries(docs(root, feature)[0])).values() for c in ids}) \
        if backed else 0
    if cited_count > 10:
        notes.append(P.problem("too_many_criteria", f"warning: {cited_count} cited criteria: a change takes about "
                               "10; split the slice", severity="warning"))
    traced = trace(root, feature) or []  # advisory: a note, never a failure, until its false-positive rate is known
    notes += [P.problem(getattr(t, "code", "trace_finding"), f"trace: {t}", severity="warning") for t in traced]
    rec["last"] = {"at": vf.now(), "tree": vf.worktree_tree(root), "head": vf.git_head(root),
                   "result": "fail" if failures else "pass", "seconds": round(time.time() - started, 1),
                   "failures": failures, "manual": manual, "drift": drifted or [], "skipped": skipped,
                   "trace": traced, "repos": repo_trees(root, feature), "test_output": test_output}
    save_record(root, rec, ("full", None))
    return rec["last"], notes


# Exits that mean the test never ran: shell can't execute / not found (126, 127; cmd.exe 9009), pytest no tests
# collected (5) or usage error such as an unknown node id (4), our timeout (124)
NOT_RUNNABLE = {126, 127, 9009, 5, 4, 124}
# Runner output that means the named test wasn't found. Only the runner's own lookup: an ImportError or
# AttributeError about the code under test is the normal red of a test written first
NOT_FOUND = re.compile(r"no tests ran|collected 0 items|No tests found|no tests to run|ERROR: not found:|"
                       r"has no attribute '?test\w*|\bRan 0 tests\b|^# tests 0\s*$", re.I | re.M)
TEST_OUTPUT = 1_000_000  # characters of a failing test step's output kept for the baseline waiver


def locks_tests(root, feature):
    """Whether the red step locks builder-written tests (spec 03 S4): on every track in a spec-backed repo (3.5.0),
    and on M and L in every repo (#56 P3); on S too with config's `guards.s_tests` (ADR 0032). A state file with no
    `Track:` locks nothing."""
    if spec_lock.spec_backed_repo(root):
        return True
    text = read(os.path.join(root, sdlc_layout.paths(root, feature)["state"])) or ""
    m = re.search(r"^Track:[ \t]*([A-Za-z]+)", text, re.M)
    if bool(m) and m.group(1) == "S":
        import sdlc_scopes  # noqa: PLC0415
        return "s_tests" in sdlc_scopes.guards(sdlc_scopes.gate_root(root) or root)
    return bool(m) and m.group(1) in ("M", "L")


def guarded_failures(root, feature):
    """Each guarded change (ADR 0032: a new dependency, a changed lint config, an added suppression) the user hasn't
    allowed, while config's `guards.dependencies` or `guards.lint_config` is on. No guard on: only the guards lookup."""
    import sdlc_scopes  # noqa: PLC0415
    guards = [g for g in sdlc_scopes.guards(sdlc_scopes.gate_root(root) or root) if g in ("dependencies", "lint_config")]
    if not guards:
        return []
    import guarded_changes  # noqa: PLC0415  (sibling hook: the items and the user's allow)
    try:
        text = read(os.path.join(root, sdlc_layout.paths(root, feature)["state"])) or ""
        m = re.search(r"^Base:\s*`?([0-9a-f]{4,40})`?\s*$", text, re.M)  # a commit, nothing git reads as an option
        repos = branched_repos(root, feature)
        if not m and not repos:
            return [P.problem("guarded_not_checked", "guarded changes not checked: the state file has no Base: commit",
                              target="Base")]
        left = guarded_changes.unallowed(root, m.group(1) if m else None, guards, feature, repos)
    except Exception as e:  # git failing, or anything unexpected: fail closed, never a traceback
        return [P.problem("guarded_not_checked", f"guarded changes not checked: {e}", target="Base")]
    return [P.problem("guarded_change", f"guarded change not allowed by the user: {label}", target=label,
                      fix=f"ask with AskUserQuestion, header `{guarded_changes.HEADER}`, options `Allow` and `Undo it`, "
                          "naming each label as written, without `answers` (or the user types `allow`); undo what "
                          "they don't allow")
            for _, label in left]


def file_sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def lock_failures(root, feature, rows, rec):
    """Spec 03 S4: a test file locked at its red run that changed or was deleted since, unless the state file has a
    `test-change <file> What: … Why: …` deviation and every AC whose row names the file was red at Base with the file
    as it is now (`red --at`). A file deleted that no row names any more needs only the deviation."""
    text = (read(os.path.join(root, sdlc_layout.paths(root, feature)["state"])) or "").replace("\r\n", "\n")
    deviations = (section(text, "Deviations") or "").splitlines()
    # red_at records only a run at the feature's Base or a part's Slice base; one whose base isn't behind HEAD any more
    # (a rewritten history) proves nothing about this code
    import gitq  # noqa: PLC0415  (hooks/: the one way to run git)
    at_base = {ac: r for ac, r in (rec.get("red_at_base") or {}).items()
               if r.get("base") and gitq.run(root, "merge-base", "--is-ancestor", r["base"], "HEAD")[0] == 0}
    out = []
    for f, sha in state.test_lock(text):
        now = file_sha(os.path.join(root, f))
        if now == sha:
            continue
        owners = [r["ac"] for r in rows if r["file"] == f and not r["manual"]]
        noted = any(f"test-change {f} " in line and re.search(r"What:\s*\S", line) and re.search(r"Why:\s*\S", line)
                    for line in deviations)
        rered = all((at_base.get(ac) or {}).get("sha256") == now for ac in owners) if now else not owners
        if not (noted and rered):
            what = "was deleted" if now is None else "changed"
            out.append(P.problem(
                "test_lock_changed",
                f"test lock: {f} {what} since its red run ({', '.join(owners) or 'no AC names it now'}): "
                f"record why with `state.py deviation <feature> \"test-change {f} What: … Why: …\"`, then "
                f"`verify.py red --at <Base> {' '.join(owners) or '<AC>'}` to show it still fails without the "
                "feature", target=f,
                fix=f'state.py deviation {feature} "test-change {f} What: … Why: …", then verify.py red --at <Base> '
                    f"{' '.join(owners) or '<AC>'}"))
    return out


def feature_bases(root, feature):
    """{commit: name} that `red --at` may run at: the feature's `Base:` and, while a part runs, its `Slice base:`."""
    text = read(os.path.join(root, sdlc_layout.paths(root, feature)["state"])) or ""
    names = [m.group(1) for m in (re.search(r"^Base:\s*`?([0-9a-f]{7,40})\b", text, re.M),
                                  re.search(r"^Slice:.*?\bSlice base:\s*([0-9a-f]{7,40})\b", text, re.M)) if m]
    return {commit_of(root, n): n for n in names if commit_of(root, n)}


def commit_of(root, ref):
    import gitq  # noqa: PLC0415  (hooks/: the one way to run git)
    return gitq.run(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")[1].strip() or None


def red_at(root, feature, ref, acs, timeout=1800):
    """`red --at <ref>` (spec 03 S4): the ACs' test files as they are now, run in a temporary worktree at `ref` (the
    code without the feature); each must fail there. Recorded per AC with the file's hash, all or nothing; the
    worktree is always removed."""
    held = state.test_lock(read(os.path.join(root, sdlc_layout.paths(root, feature)["state"])) or "")
    if not locks_tests(root, feature) and not held:  # a lock already written still needs its re-red (a guard since off)
        return None, [P.problem("red_at_no_lock", "red --at: the test lock is on for M and L features, S ones with "
                      "config guards.s_tests, and in a spec-backed repo (an rspec criteria.lock.json, config spec_lock "
                      "or acceptance/manifest.json); here a changed test needs no re-red", severity="info")]
    rows = test_rows(acceptance(root, feature)[1])
    chosen, reasons = [], []
    for ac in acs:
        row = next((r for r in rows if r["ac"] == ac), None)
        if not row or row["manual"]:
            reasons.append(P.problem("ac_no_test_row", f"{ac}: no test row to run at {ref}", target=ac))
        elif bundle_check(root, row) is not None:
            reasons.append(P.problem("recorded_test_not_locked", f"{ac}: a recorded acceptance test isn't locked: its "
                                     "manifest's sha256 guards it", target=ac))
        elif spec_lock.inside(root, row["file"]) is None:  # it is copied into the temporary worktree
            reasons.append(P.problem("test_file_outside_repo", f"{ac}: {row['file']} isn't a path inside the repo",
                                     target=row["file"]))
        elif not os.path.isfile(os.path.join(root, row["file"])):
            reasons.append(file_missing(ac, row["file"], root))
        else:
            chosen.append(row)
    bases = feature_bases(root, feature)
    base = commit_of(root, ref)
    if base not in bases:
        reasons.append(P.problem("red_at_wrong_base", f"red --at {ref}: that isn't the feature's Base or its part's "
                                 f"Slice base ({', '.join(bases.values()) or 'none recorded'}); the changed test must "
                                 "fail on the code the feature or part started from", target=ref,
                                 fix=f"verify.py red --at {next(iter(bases.values()), '<Base>')} <ACs>"))
    if reasons:
        return None, reasons
    import gitq  # noqa: PLC0415  (hooks/: the one way to run git)

    def git(*args):
        return gitq.run(root, *args)
    # A run killed mid-way leaves its worktree folder behind, which prune keeps: remove those first
    listed = git("worktree", "list", "--porcelain")[1]
    for line in listed.splitlines():
        folder = os.path.dirname(line[9:])
        if line.startswith("worktree ") and os.path.basename(folder).startswith("sdlc-red-at-"):
            try:
                # A day: longer than any run, whatever its --timeout and number of rows, so a live one stays
                stale = time.time() - os.path.getmtime(folder) > 24 * 3600
            except OSError:
                stale = True
            if stale:
                git("worktree", "remove", "--force", line[9:])
                shutil.rmtree(folder, ignore_errors=True)
    git("worktree", "prune")
    tmp = tempfile.mkdtemp(prefix="sdlc-red-at-")
    tree = os.path.join(tmp, "base")
    try:
        code, _, err = git("worktree", "add", "--detach", tree, ref)
        if code:
            return None, [P.problem("red_at_no_worktree", f"red --at {ref}: no worktree "
                                    f"({err.strip()[-300:]})", target=ref)]
        for row in chosen:
            dest = os.path.join(tree, row["file"])
            os.makedirs(os.path.dirname(dest) or tree, exist_ok=True)
            shutil.copyfile(os.path.join(root, row["file"]), dest)
        ran = {}
        for row in chosen:
            code, out = run_once(ran, row["run"], tree, timeout)
            if code == 0:
                reasons.append(P.problem("test_passes_without_feature", f"{row['ac']}: its test passes at {ref}, "
                                         "without the feature, so it proves nothing", target=row["ac"]))
            elif code in NOT_RUNNABLE or NOT_FOUND.search(out):
                reasons.append(P.problem("test_did_not_run", f"{row['ac']}: the test did not run at {ref} (exit "
                                         f"{code})\n{out[-500:]}", target=row["ac"], fix=CHECK_CELLS))
    finally:
        git("worktree", "remove", "--force", tree)
        shutil.rmtree(tmp, ignore_errors=True)
        git("worktree", "prune")
    if reasons:
        return None, reasons
    rec = load_record(root)
    if rec.get("feature") != feature:
        rec = {"feature": feature}
    at = vf.now()
    for row in chosen:
        rec.setdefault("red_at_base", {})[row["ac"]] = {"at": at, "ref": ref, "base": base, "file": row["file"],
                                                        "sha256": file_sha(os.path.join(root, row["file"]))}
    save_record(root, rec)
    return [r["ac"] for r in chosen], []


# --- recorded acceptance tests (spec 03 S3, contracts C4) ------------------------------------------------------

BUNDLE = "acceptance"
CONTRACTS = os.path.join(HERE, "contracts", "v1", "contracts.py")
RUNNERS = ("http", "playwright", "maestro")  # contracts v1 runs HTTP replay; Playwright and Maestro run their own


def bundle_check(root, row):
    """None when the row's test isn't in the repo's acceptance/ bundle; else (manifest entry, problem or None). Only
    an open entry whose file matches its sha256, for a runner there is, runs."""
    rel = (row.get("file") or "").replace("\\", "/")
    if not rel.startswith(BUNDLE + "/"):
        return None
    ac = row["ac"]
    text = read(os.path.join(root, BUNDLE, "manifest.json"))
    if text is None:  # a folder that happens to be named acceptance: the repo's own tests
        return None
    try:
        manifest = json.loads(text)
    except ValueError:
        manifest = None
    if not isinstance(manifest, dict) or not isinstance(manifest.get("tests"), list):
        return {}, f"{ac}: {BUNDLE}/manifest.json isn't a manifest (an object with tests), so {rel} can't be trusted"
    entry = next((t for t in manifest.get("tests") or [] if isinstance(t, dict)
                  and t.get("path") == rel[len(BUNDLE) + 1:]), None)
    if entry is None:
        return {}, f"{ac}: {rel} isn't in {BUNDLE}/manifest.json"
    if entry.get("visibility") != "open":
        return entry, f"{ac}: {rel} is a hidden test: the builder never runs it"
    if entry.get("runner") not in RUNNERS:
        return entry, f"{ac}: not run: no runner for {entry.get('runner')!r} in contracts v1"
    if entry.get("runner") == "maestro" and not shutil.which("maestro"):  # `maestro test <path>`, as rspec records
        return entry, f"{ac}: not run: maestro not installed"
    if file_sha(os.path.join(root, rel)) != entry.get("sha256"):
        return entry, (f"{ac}: {rel} differs from the sha256 in {BUNDLE}/manifest.json: a recorded test changes only "
                       "through the spec's amend flow")
    return entry, None


DEPARTURE_CELL = re.compile(r"departure\s+(D-\d{3,})", re.I)
DEPARTURES = "docs/departures.yaml"  # contracts C5; product-rebuild's one registry, at the workbench or repo root
NO_BUILDER_ROW = ("{ac}: a departure row needs a builder test row beside it (`| {ac} | <test file> › <name> | "
                  "<command> |`) that proves the behaviour")
CHECK_CELLS = "check the AC's Test and Run cells: the command must run exactly that test"


def no_row(ac, departure_only):
    if departure_only:
        return P.problem("departure_needs_builder_row", NO_BUILDER_ROW.format(ac=ac), target=ac,
                         fix=f"add `| {ac} | <test file> › <name> | <command> |` beside the departure row")
    return P.problem("ac_no_test_row", f"{ac}: no row in ## Acceptance tests", target=ac,
                     fix=f"add `| {ac} | <test file> › <name> | <command> |` to ## Acceptance tests")


def file_missing(ac, file, root=None):
    """A test row's file that isn't there; in a workbench, the app repo that holds that path is named, since every path
    in the record is from the workbench root (3.31.7 smoke test K4 wrote one from inside the repo)."""
    inside = []
    try:
        import sdlc_scopes  # noqa: PLC0415
        if root and sdlc_scopes.is_workbench(root):
            inside = [r["name"] for r in sdlc_scopes.manifest(root)
                      if os.path.isfile(os.path.join(root, r["name"], file))]
    except Exception:  # a broken workbench.json: the plain message
        inside = []
    if inside:
        return P.problem("test_file_missing", f"{ac}: {file} not found: paths are from the workbench root "
                         f"(`{inside[0]}/{file}`)", target=file,
                         fix=f"write the Test cell as `{inside[0]}/{file}`, and its Run command from the workbench "
                         f"root (`cd {inside[0]} && …`)")
    return P.problem("test_file_missing", f"{ac}: {file} not found", target=file)


def departure_check(root, row):
    """#68: None when the row's departure is decided in docs/departures.yaml and covers the criterion of the recorded
    test its Run cell names; else the reason. The file is read with the vendored contracts' parser and checks (C5)."""
    ac, did = row["ac"], row["departure"]
    rel = row["run"].split("›")[0].strip().strip("`").strip()
    found = bundle_check(root, {"ac": ac, "file": rel})
    entry = found[0] if found else None
    if not entry or not isinstance(entry.get("criterion"), str):
        return (f"{ac}: departure {did} must name the recorded test it sets aside in its Run cell (an {BUNDLE}/ path "
                f"listed in {BUNDLE}/manifest.json), not {rel or 'nothing'}")
    text = read(os.path.join(root, DEPARTURES))
    if text is None:
        return f"{ac}: departure {did}: {DEPARTURES} not found"
    try:
        c = contracts()
        data = c.parse_yaml(text)
        issues = [m for s, m in c.check_departures(data) if s in ("error", "blocked")]
    except Exception as e:  # noqa: BLE001  a malformed registry is a failure with its reason, never a traceback
        return f"{ac}: departure {did}: {DEPARTURES} can't be read ({type(e).__name__}: {e})"
    d = next((x for x in data if isinstance(x, dict) and x.get("id") == did), None) if isinstance(data, list) else None
    if d is None:
        return f"{ac}: departure {did} isn't in {DEPARTURES}" + (f" ({issues[0]})" if issues else "")
    if d.get("status") == "proposed":
        return f"{ac}: departure {did} is proposed: a person decides it (decided_by) before it sets a test aside"
    if not d.get("decided_by"):
        return f"{ac}: departure {did} has no decided_by: nobody decided it"
    mine = [m for m in issues if m.startswith(did + ":") or m.startswith(did + " ") or not m.startswith("D-")]
    if mine:
        return f"{ac}: departure {did}: {DEPARTURES} isn't valid: {mine[0]}"
    if entry["criterion"] not in (d.get("criteria") or []):
        return f"{ac}: departure {did} doesn't cover {entry['criterion']}, the criterion of {rel}"
    return None


_CONTRACTS = []


def contracts():
    """The vendored contracts v1 module (C5's parser and checks), loaded once."""
    if not _CONTRACTS:
        import importlib.util
        spec = importlib.util.spec_from_file_location("sdlc_contracts_v1", CONTRACTS)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _CONTRACTS.append(module)
    return _CONTRACTS[0]


def resolve(cmd):
    """`contracts.py …` in a Run cell is the vendored contracts runner, run by this Python."""
    m = re.match(r"\s*contracts\.py\b", cmd)
    if not m:
        return cmd
    exe, script = sys.executable.replace("\\", "/"), CONTRACTS.replace("\\", "/")
    return f'"{exe}" "{script}"' + cmd[m.end():]


def accept_target(root):
    """((start command, base URL, cwd), None) from config `accept` (the root's, else the one package that sets a
    start), or (None, the reason it can't start)."""
    import sdlc_scopes  # noqa: PLC0415
    config, why = sdlc_scopes.repo_config(root)
    if why:
        return None, f"not run: {why}"
    found = [(sc["accept"], sc["path"]) for sc in scaffold.scopes(config)
             if isinstance(sc.get("accept"), dict) and sc["accept"].get("start")]
    wrong = sdlc_scopes.codebase_problem(root, config)
    if wrong:
        return None, wrong
    if isinstance(config.get("accept"), dict) and config["accept"].get("start"):
        found = [(config["accept"], sdlc_scopes.code_root(config) or ".")]  # a separated workbench: the codebase
    if len(found) != 1:
        return None, ("not run: accept.start and accept.base_url aren't set in .sdlc/config.json" if not found else
                      "not run: several packages set accept.start; set the root's accept to choose")
    accept, path = found[0]
    if not accept.get("base_url"):
        return None, "not run: accept.base_url isn't set in .sdlc/config.json"
    return (accept["start"], accept["base_url"], os.path.join(root, path)), None


class Build:
    """The local build recorded tests run against: started by the first row that needs it, stopped by close()."""
    WAIT = 60

    def __init__(self, root):
        self.root, self.proc, self.env, self.error, self.started = root, None, None, None, False

    def ensure(self):
        """None once the build answers; else the reason it isn't running (kept in self.error)."""
        if self.started:
            return self.error
        self.started = True
        target, self.error = accept_target(self.root)
        if self.error:
            return self.error
        start, url, cwd = target
        if answers(url):
            self.error = (f"not run: something already answers at {url}; stop it, so the tests reach the build "
                          "this run starts")
            return self.error
        sh = scaffold.shell()
        spawn = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                 else {"start_new_session": True})
        try:
            self.proc = subprocess.Popen(sh + [start] if sh else start, shell=not sh, cwd=cwd,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **spawn)
        except OSError as e:
            self.error = f"not run: accept.start didn't start ({e})"
            return self.error
        deadline = time.time() + self.WAIT
        while time.time() < deadline:
            if self.proc.poll() is not None:
                self.error = f"not run: accept.start exited ({self.proc.returncode}) before {url} answered"
                return self.error
            if answers(url):
                break
            time.sleep(0.25)
        else:
            self.error = f"not run: the build at {url} didn't answer within {self.WAIT}s"
            return self.error
        self.env = {"ACCEPT_BASE_URL": url}
        return None

    def close(self):
        """Stops the build and everything it started (a shell, a dev server's children). POSIX: the whole process
        group, even once its first process has exited. Windows: the tree under the first process, while it runs
        (taskkill can't find children whose parent has exited)."""
        if not self.proc:
            return
        if os.name == "nt":
            if self.proc.poll() is None:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)], capture_output=True)
        else:
            import signal
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(self.proc.pid, sig)
                except OSError:  # the group is gone
                    break
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    continue
                time.sleep(0.2)  # the group's other processes get the same signal; give them a moment
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def nothing_listens_here(url):
    """True when `url` names this machine and no address of it accepts on its port. Windows retries a refused
    loopback connection for about 2 s (twice for localhost: ::1, then 127.0.0.1), so a short connect timeout
    answers instead; a local port that something listens on accepts at once. Other hosts: False, so the HTTP
    request decides."""
    import socket
    import urllib.parse
    try:
        parts = urllib.parse.urlsplit(url)
        host, port = parts.hostname or "", parts.port or (443 if parts.scheme == "https" else 80)
        if host not in ("localhost", "::1") and not host.startswith("127."):
            return False
        for family, kind, proto, _, addr in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
            with socket.socket(family, kind, proto) as s:
                s.settimeout(0.5)
                if s.connect_ex(addr) == 0:
                    return False
        return True
    except (OSError, ValueError):  # a bad port or a name that doesn't resolve: the HTTP request says
        return False


def answers(url):
    """Any HTTP answer from `url`, an error status included."""
    if nothing_listens_here(url):
        return False
    try:
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=2).close()
        return True
    except urllib.error.HTTPError:
        return True
    except (urllib.error.URLError, OSError, ValueError):
        return False


def red(root, feature, acs, timeout=1800):
    """({AC: exit code}, []) when every AC's test fails as it should before its code exists, else (None, reasons)
    and nothing is recorded: a batch is recorded whole or not at all."""
    rows, codes, reasons, ran = acceptance(root, feature)[1] or [], {}, [], {}
    build = Build(root)
    try:
        for ac in acs:
            code, reason = red_one(root, rows, ac, timeout, ran, build)
            if reason:
                reasons.append(reason)
            else:
                codes[ac] = code
    finally:
        build.close()
    if reasons:
        return None, reasons
    # The test lock (spec 03 S4), on M and L, S with config guards.s_tests, and in a spec-backed repo: each builder-written test, as it was when it
    # failed; recorded tests have their manifest's hash instead
    entries = []
    for row in test_rows(rows) if locks_tests(root, feature) else ():
        if row["ac"] in codes and not row["manual"] and bundle_check(root, row) is None:
            entries += [row["file"], file_sha(os.path.join(root, row["file"]))]
    if entries:
        try:
            state.run(argparse.Namespace(root=root, feature=feature, cmd="lock", entries=entries))
        except state.Refused as e:
            return None, [P.problem("test_lock_not_written", f"test lock not written: {e}")]
    rec = load_record(root)
    if rec.get("feature") != feature:
        rec = {"feature": feature}
    at, tree = vf.now(), vf.worktree_tree(root)
    for ac, code in codes.items():
        rec.setdefault("red", {})[ac] = {"at": at, "tree": tree, "exit": code}
    save_record(root, rec, *[("red", ac) for ac in codes])
    return codes, []


def run_once(ran, cmd, root, timeout, env=None):
    """One test may prove several ACs (their rows share its Run command): it runs once per verify call."""
    if cmd not in ran:
        ran[cmd] = run(cmd, root, timeout, env)
    return ran[cmd]


def red_one(root, rows, ac, timeout, ran, build):
    """(exit code, None) when the AC's test fails as it should, else (None, reason)."""
    row = next((r for r in test_rows(rows) if r["ac"] == ac), None)
    if not row:
        return None, no_row(ac, any(r["ac"] == ac for r in rows))  # only a departure row, or none
    if row["manual"]:
        return None, P.problem("manual_row_no_test", f"{ac}: a manual row has no test to run", target=ac)
    if not os.path.exists(os.path.join(root, row["file"])):
        return None, file_missing(ac, row["file"], root)
    recorded = bundle_check(root, row)
    if recorded and recorded[1]:
        return None, P.tag("recorded_test_invalid", [recorded[1]])[0]
    env = None
    if recorded:
        if build.ensure():
            return None, P.problem("acceptance_build_failed", f"{ac}: {build.error}", target=ac)
        env = build.env
    code, out = run_once(ran, resolve(row["run"]) if recorded else row["run"], root, timeout, env)
    if code == 0:
        return None, P.problem("test_passes_before_code", f"{ac}: its test passes before its code exists, so it "
                               "proves nothing", target=ac,
                               fix="make the test check the new behaviour, so it fails until the code exists")
    # The vendored runner says `not run: <reason>` when it couldn't run a recorded test; for the project's own tests
    # that text is ordinary output
    if code in NOT_RUNNABLE or NOT_FOUND.search(out) or recorded and "not run: " in out:
        return None, P.problem("test_did_not_run", f"{ac}: the test did not run (exit {code}): check the Test and "
                               f"Run cells\n{out[-500:]}", target=ac, fix=CHECK_CELLS)
    if row["file"].endswith(".py") and re.search(r"\b(SyntaxError|IndentationError)\b", out):
        # Both must hold: this Python may be older than the project's, so its own parse alone proves nothing
        import ast  # noqa: PLC0415
        try:
            ast.parse(read(os.path.join(root, row["file"])) or "")
        except SyntaxError as e:
            return None, P.problem("test_file_unparsable", f"{ac}: {row['file']} doesn't parse (line {e.lineno}: "
                                   f"{e.msg}), so its failure proves nothing about the code", target=ac,
                                   fix="fix the test file, then run the red step again")
    return code, None


def status(root, feature):
    """Whether Review can reuse the last verify: it passed, the hook's own copy agrees, and the code is unchanged."""
    rec = load_record(root)
    if rec.get("feature") != feature:
        rec = {}
    try:
        hook = json.loads(read(os.path.join(root, ".sdlc", ".work", "verify-freshness.json")) or "{}")
    except ValueError:
        hook = {}
    hook = (hook.get("verify") or {}) if hook.get("feature") == feature else {}
    last, hook_last = rec.get("last") or {}, hook.get("last") or {}
    current = vf.worktree_tree(root)
    if last.get("result") != "pass":
        reason = "no passing verify recorded"
    elif last.get("skipped"):
        reason = "the last verify was one part's: later parts' ACs weren't checked"
    elif hook_last.get("result") != "pass":
        reason = "hook record missing or unknown"
    elif hook_last.get("tree") != last.get("tree") or set(rec.get("red") or {}) - set(hook.get("red") or {}):
        reason = "records disagree"
    elif current != last.get("tree") and vf.changed_code_files(root, last.get("tree"), current) != []:
        reason = "code changed since verify"  # docs and the record (change.md, a lesson) don't count; unknown does
    else:
        reason = ""
    if not reason:  # a workbench: each branched repo's tree as the run saw it (a missing tree is a change)
        ran = last.get("repos") or {}
        moved = [n for n, t in repo_trees(root, feature).items() if not t or ran.get(n) != t]
        reason = f"code changed in {', '.join(moved)} since verify" if moved else ""
    # The current tree and HEAD: what `state.py verified` records and Ship checks against (the core's "Verified tree")
    return {"reuse": not reason, "reason": reason, "manual": last.get("manual", []), "drift": last.get("drift", []),
            "trace": last.get("trace", []), "red": sorted(rec.get("red") or {}), "tree": current, "head": vf.git_head(root)}


def active_feature(root):
    return next((name for name, _ in sdlc_layout.active(root)), None)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--feature")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--at", metavar="REF", help="red only: run the ACs' current tests at REF (the feature's Base)")
    ap.add_argument("--json", action="store_true",
                    help="print one JSON document: result, then each problem's severity, code, message, target, fix")
    ap.add_argument("action", nargs="?", choices=["red", "status", "trace"])
    ap.add_argument("acs", nargs="*")
    a = ap.parse_intermixed_args(argv)  # `red --at <ref> AC-001`: an option between positionals (Python < 3.12)
    root = os.path.abspath(a.root)
    feature = a.feature or active_feature(root)

    def report(result, problems, lines, code, **extra):
        """Plain text: the lines as before. --json: one document on stdout, the same problems with their codes."""
        if a.json:
            P.emit(result, problems, **({"feature": feature} if feature else {}), **extra)
        else:
            for line in lines:
                print(line)
        return code

    if not feature:
        return report("error", [P.problem("no_active_feature", "verify: no active feature (pass --feature)",
                                          fix="pass --feature <name>")],
                      ["verify: no active feature (pass --feature)"], 2)
    if a.action == "status":
        print(json.dumps(status(root, feature), indent=2))
        return 0
    if a.action == "trace":
        cited = spec_backed(root, feature) if spec_lock.spec_backed_repo(root) else None
        found = trace(root, feature)
        if found is None and cited is None:
            return report("none", [], ["trace: no spec refs in the ACs, nothing to trace"], 0)
        found = P.tag("criterion_citation", cited or []) + (found or [])
        return report("findings" if found else "traced", found,
                      found + [f"trace {feature}: " + (f"{len(found)} finding(s)" if found else "traced")],
                      1 if found else 0)
    if a.action == "red":
        if not a.acs or not all(AC_ID.fullmatch(ac) for ac in a.acs):
            usage = "verify red: name the acceptance criteria, e.g. AC-001 AC-002"
            return report("error", [P.problem("usage", usage, fix="verify.py red AC-001 AC-002")], [usage], 2)
        if a.at:
            done, reasons = red_at(root, feature, a.at, a.acs, a.timeout)
            lines = list(reasons) or [f"{ac}: fails at {a.at} with its test as it is now" for ac in done]
            lines.append("nothing recorded" if reasons else "recorded: the changed tests still fail without the feature")
            return report("refused" if reasons else "recorded", reasons, lines, 1 if reasons else 0,
                          **({} if reasons else {"red_at": a.at, "acs": list(done)}))
        codes, reasons = red(root, feature, a.acs, a.timeout)
        lines = list(reasons) or [f"{ac}: red recorded (exit {code})" for ac, code in codes.items()]
        lines.append("nothing recorded: fix those tests and rerun the whole batch" if reasons else "now write their code")
        return report("refused" if reasons else "recorded", reasons, lines, 1 if reasons else 0,
                      **({} if reasons else {"red": codes}))
    if a.at:
        usage = "verify: --at goes with red"
        return report("error", [P.problem("usage", usage, fix="verify.py red --at <Base> <ACs>")], [usage], 2)
    last, notes = full(root, feature, a.timeout)
    lines = notes + last["failures"]
    if last["manual"]:
        lines.append("checked by reading, not by a test: " + ", ".join(last["manual"]))
    lines.append(f"verify {feature}: {last['result'].upper()} ({last['seconds']}s)")
    if last["result"] == "pass":
        lines.append(f"head {last['head']} tree {last['tree']}")
    extra = {"seconds": last["seconds"], "manual": last["manual"]}
    if last["result"] == "pass":
        extra.update(head=last["head"], tree=last["tree"])
    return report(last["result"], notes + last["failures"], lines, 0 if last["result"] == "pass" else 1, **extra)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
