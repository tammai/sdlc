#!/usr/bin/env python3
"""sdlc trust anchor: changes to what verification trusts reach the user instead of happening silently.

The files the other hooks trust (state.md, change.md, baseline.md, config.json) are writable by the agent they
check, so this can't prevent a change; it makes one visible. For each active feature, on Stop:
  - `Track:`, `Risk:`, `Top model:`, `Base:` or `Process:` differs from the value first seen, unless the change only
    makes the process stricter (Track up, Risk low → high): that becomes the new anchor and is shown to the user
    without blocking, since they approved it already
  - `.sdlc/baseline.md` lists a failing test it didn't at the feature's `Base:` commit (it may only shrink)
  - the state file's `## Test lock` lost a line or a locked file's hash changed (it may only grow; a new line passes
    without a word, since the red step adds them)
  - the commands in `.sdlc/config.json` differ from those at `Base:` (a Base with no config: from those first seen)
  - `change.md`'s AC entries, acceptance-test rows, must-never-break lines or Out of scope requirement IDs changed after
    the feature entered Review (Stage 3); only adding ACs, their rows or must-never-break lines is shown without
    blocking, like a stricter field; the record's prose (Why, Decisions, Failure modes) isn't watched
  - the feature left Review while code differed from its last full test run, or moved past Review without a
    passing full run of the current code, at every size (that run is Review's evidence)
  - leaving Review while the latest round of a review's report says `VERDICT: FAIL`, unless the user waived it
  - verify.py's record of its last run differs from the freshness hook's own copy (a hand-edited record)
  - a feature seen active stopped being active, other than by finishing (`Status: done`); one that finished since the
    last Stop gets every check above once more on the next, so a criterion changed in the turn that ships still shows
Only current features (`Process: 3`) are anchored; an older one is migrated by `state.py migrate`, and a current one whose `Process:`
line changes keeps its anchor, so the change is a notice. A new notice doesn't block the stop (Claude Code labels a blocked
Stop "Stop hook reported a problem", which reads as an error, not a question): the user sees it as a systemMessage, and
the next prompt carries it to the agent, which explains it and asks before the user's request; that prompt accepts
nothing. Only autopilot.py --queue's headless session (SDLC_AUTOPILOT), where no one sees it and no prompt follows,
blocks once, so the agent records it and ends. After it, the user's reply accepts it: the values its notices showed become the new anchor. Only the user's
reply clears a notice: a later prompt, or their answer to an AskUserQuestion headed `Trust anchor` that user_answer.py
saw asked without answers. A damaged record is a notice too; a deleted one can't be told from a first run (Known
gaps in spec 02). State: .sdlc/.work/trust-anchor.json. Any error: no output.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

import sdlc_layout  # sibling module: where feature state and sdlc documents live
import user_answer  # sibling hook: an AskUserQuestion answer the user gave in the dialog
import verify_freshness as vf  # sibling hook: project root, git, worktree trees, freshness state

STATE = os.path.join(".sdlc", ".work", "trust-anchor.json")
HEADER = "Trust anchor"  # the AskUserQuestion header whose answer accepts the notices
DONE = "_done"  # the record's list of finished features already seen, so a new one is checked once
ASK = "_ask"  # the record's notices said at a Stop that the next prompt still has to carry to the agent
# Base: the baseline and commands are compared at it. Process: 3 marks a current feature, the only kind the hooks act on
FIELDS = ("Track", "Risk", "Top model", "Base", "Process")
# Ordered weakest first: a move up one of these only adds checks, so it needs no second word from the user
STRICTER = {"Track": ("s", "m", "l"), "Risk": ("low", "high")}


def field(text, name):
    # Same matching as the hooks that act on these fields (model_router: re.I); every line counts, not just the first
    found = re.findall(rf"^{name}:\s*(\S+)", text, re.M | re.I)
    return ",".join(found) if found else None


def stage(text):
    return sdlc_layout.stage_of(text)


def stricter(name, before, after):
    order = STRICTER.get(name, ())
    before, after = (before or "").lower(), (after or "").lower()
    return before in order and after in order and order.index(after) > order.index(before)


def baseline_failures(text):
    """The failing tests the baseline lists, as `package | test` keys (swapping one for another still shows)."""
    import sdlc_scopes  # noqa: PLC0415  (the one baseline reader)
    return sorted({f"{pkg} | {test}" for pkg, test in sdlc_scopes.baseline_tests(text)})


def printable(text):
    """A notice as the user sees it: control, format and line-separator characters (ESC sequences, bidi overrides)
    become `?`, whatever file the value came from (baseline rows, state fields, file names; round-2 review N6)."""
    import unicodedata  # noqa: PLC0415
    return "".join("?" if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") else c for c in text)


def shown_path(path):
    """A configured path as a notice may print it: one holding a control character is "another path", as Ship says."""
    import sdlc_scopes  # noqa: PLC0415
    return "another path" if sdlc_scopes.odd_name(path) else path


def baseline_at(root, base):
    """(path now, its text now, its text at `base` or None, path config named at `base`): the configured baseline
    (sdlc_scopes.configured_baseline), read inside the repo only, never through a link."""
    import sdlc_scopes  # noqa: PLC0415
    try:
        cfg = sdlc_scopes.read_repo_json(root, ".sdlc/config.json")
    except (OSError, ValueError):
        cfg = {}
    path = sdlc_scopes.configured_baseline(root, cfg)
    try:
        then_cfg = json.loads(vf.git(root, "show", f"{base}:./.sdlc/config.json") or "{}")
    except ValueError:
        then_cfg = {}
    then = sdlc_scopes.configured_baseline(root, then_cfg)
    if sdlc_scopes.odd_name(path) or os.path.isabs(path) or path == ".." or path.startswith("../"):
        return path, None, None, then  # out of the repo or unprintable: never read
    return path, sdlc_scopes.read_repo_text(root, path), vf.git(root, "show", f"{base}:./{path}"), then


def commands(text):
    try:
        cfg = json.loads(text or "{}")
    except ValueError:
        return None
    # docs_dir too: the freshness hook and the role guard treat that folder as non-code
    watched = {"commands": cfg.get("commands"), "packages": cfg.get("packages"), "docs_dir": cfg.get("docs_dir")}
    if cfg.get("separated") is not None:  # ADR 0034: where the commands run, and whether they run there at all
        watched.update(separated=cfg.get("separated"), workbench=cfg.get("workbench"))
    if cfg.get("branch_pattern") is not None:
        watched["branch_pattern"] = cfg.get("branch_pattern")
    if cfg.get("done") not in (None, []):  # only when set: an anchor taken before `done` existed still matches
        watched["done"] = cfg.get("done")
    return json.dumps(watched, sort_keys=True)


_STATE = None  # scripts/state.py, the one lock reader


def _lock_entries(text):
    """`## Test lock` as `<file> sha256:<hash>` entries, read by verify.py's own reader (state.test_lock), so a line it
    can't read counts as gone."""
    global _STATE
    if _STATE is None:  # loaded by its path: a project's own `state.py` on PYTHONPATH must never stand in for it
        import importlib.util  # noqa: PLC0415
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "state.py")
        spec = importlib.util.spec_from_file_location("sdlc_state", path)
        _STATE = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_STATE)
    state = _STATE
    return sorted(f"{f} sha256:{sha}" for f, sha in state.test_lock(text))


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:  # a bad byte must not end the hook unheard
            return f.read()
    except OSError:
        return None


def check(root, name, text, anchor, shown):
    """Notices for one feature; stricter field changes go to `shown`; updates `anchor` with what was seen."""
    notices = []
    located = sdlc_layout.features(root).get(name, {})
    intents = os.path.join(root, located.get("intents", ""))
    for f in FIELDS:
        now = field(text, f)
        first = anchor.setdefault("fields", {}).setdefault(f, now)
        if now != first and stricter(f, first, now):
            anchor["fields"][f] = now  # the new anchor, so moving back down is still a notice
            shown.append(f"{f}: {first} → {now}")
        elif now != first:
            notices.append(f"{f}: {first} → {now}")
    base = vf.feature_base(root, name)
    if base:
        where, text_now, at_base, then = baseline_at(root, base)
        now = baseline_failures(text_now)
        if then != where:
            notices.append(f"config's `baseline` named {shown_path(then)} at Base: and names {shown_path(where)} now")
        elif at_base is not None:
            added = sorted(set(now) - set(anchor.get("baseline_ok", baseline_failures(at_base))))
            if added:
                notices.append(f"{shown_path(where)} lists failing tests it didn't at Base: {', '.join(added[:5])}")
        anchor["baseline_seen"] = now
        import sdlc_scopes  # noqa: PLC0415  (a config linked out of the repo reads as absent, as verify reads it)
        cmds_now = commands(sdlc_scopes.read_repo_text(root, ".sdlc/config.json"))
        cfg_base = vf.git(root, "show", f"{base}:./.sdlc/config.json")
        # A Base with no config (the feature began before setup was committed): the config as first seen is the
        # anchor, as Track and Risk are; Base is a watched field, so moving it to one with a config is its own notice
        cmds_base = commands(cfg_base) if cfg_base is not None else anchor.setdefault("commands_first", cmds_now)
        if (cmds_base or cfg_base is None) and cmds_now != anchor.get("commands_ok", cmds_base):
            notices.append("the commands, docs_dir or done (Definition of Done) in .sdlc/config.json differ from Base")
        anchor["commands_seen"] = cmds_now
    # The test lock only grows: the red step adds lines and `state.py lock` keeps a file's first hash, so a line gone
    # or rehashed is someone weakening a locked test's proof; a new line joins the anchor without a word
    lock_now = _lock_entries(text)
    held = anchor.setdefault("lock", lock_now)
    if not isinstance(held, list) or not all(isinstance(e, str) for e in held):
        notices.append("the trust anchor's record of ## Test lock was damaged")
        held = []
    gone = sorted({e.rsplit(" sha256:", 1)[0] for e in held if e not in lock_now})
    if gone:
        notices.append(f"## Test lock lost or rehashed {', '.join(gone[:5])} (the red step only adds lines)")
    else:
        anchor["lock"] = sorted(set(held) | set(lock_now))
    anchor["lock_seen"] = lock_now
    st = stage(text)
    # The change file up to its review sections, which Review writes (blank lines before them don't count); else
    # spec.md
    spec = read(os.path.join(root, located["change"])) if located.get("change") else None
    spec = re.split(r"^## Review\b", spec, maxsplit=1, flags=re.M)[0].rstrip() if spec is not None else read(
        os.path.join(intents, "spec.md"))
    if spec is not None:  # the Definition of Done is ticked at Ship, after Review began: not part of the anchor
        import sdlc_scopes  # noqa: PLC0415  (one heading rule with ship.py)
        spec = re.sub(sdlc_scopes.DONE_HEADING + r".*?(?=^##\s|\Z)", "", spec, flags=re.M | re.S).rstrip()
    model = spec_model(spec) if spec is not None else None
    digest = hashlib.sha256(json.dumps(model, sort_keys=True).encode("utf-8")).hexdigest() if spec is not None else None
    if "spec" in anchor and "spec_model" not in anchor and spec is not None and anchor["spec"] == hashlib.sha256(
            spec.encode("utf-8")).hexdigest():  # an anchor from before 3.31.4 (the whole text's digest), unchanged
        anchor.update(spec=digest, spec_model=model)
    anchor["spec_seen"], anchor["spec_model_seen"] = digest, model
    if st is not None and st >= sdlc_layout.REVIEW:
        first = anchor.setdefault("spec", digest)
        anchor.setdefault("spec_model", model)
        if digest != first and only_added(anchor.get("spec_model"), model):
            anchor["spec"], anchor["spec_model"] = digest, model  # the new anchor: removing one later still shows
            shown.append("change.md gained acceptance criteria, their test rows or must-never-break lines "
                         "(nothing removed or reworded)")
        elif digest != first:
            notices.append("change.md's criteria or tests changed after the feature entered Stage 3")
    prev = anchor.get("stage")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Stops are samples: a turn can run Build, Review and Ship between two of them, so passing Review is judged by
    # its evidence, a passing full run of the current code, at every size (there is no verifier round)
    if prev is not None and prev < sdlc_layout.REVIEW < (st or 0) and not suite_passed(root, name):
        notices.append(f"went from Stage {prev} to Stage {st} without Stage {sdlc_layout.REVIEW}")
    leaving_review = prev == sdlc_layout.REVIEW and st is not None and st > sdlc_layout.REVIEW
    if leaving_review:
        changed = changed_since_full_run(root, name)
        # Accepting covers this exact code, not these file names: new untested code in the same files is new
        anchor["untested_seen"] = vf.worktree_tree(root) if changed else None
        if changed and anchor["untested_seen"] != anchor.get("untested_ok"):
            notices.append(f"left Stage {sdlc_layout.REVIEW} for Stage {st} with code changed since the last full test run: "
                           + ", ".join(changed[:5]))
        if not changed and last_run_failed(root, name) and "baseline failures waived" not in text:
            # The code is the code that was tested, and that run failed (Ship's own baseline waiver is logged)
            notices.append(f"left Stage {sdlc_layout.REVIEW} for Stage {st} though the last full test run failed")
    # A review's report decides its findings: leaving Review needs the latest round's VERDICT lines to pass
    if prev is not None and st is not None and prev <= sdlc_layout.REVIEW < st:
        failed = failed_verdicts(root, name)
        if failed and not waived(text, failed):
            notices.append(f"left Stage {sdlc_layout.REVIEW} while a review's verdict is FAIL: " + ", ".join(failed))
    disagree = verify_records_disagree(root, name)
    if disagree:
        notices.append(f"verify records disagree: {disagree}")
    anchor["stage"] = st
    anchor["stop_time"] = now
    return notices


AC_ENTRY = re.compile(r"^\s*[-*+]\s+\*\*(AC-\d{3})\*\*")  # spec_lock.AC_ENTRY's shape: `- **AC-001** …`
TABLE_ROW = re.compile(r"^\s*\|\s*(AC-\d{3})\s*\|(.*?)\|(.*?)\|\s*$")  # verify.py's acceptance-table row
# What verify reads as setting a requirement aside in `## Out of scope`: an FR or a spec criterion ID
SET_ASIDE = re.compile(r"\bFR-\d{3}\b|\bF-[A-Z][A-Z0-9]*-[0-9]+\.AC[0-9]+\b")
WATCHED = ("Acceptance criteria", "Acceptance tests", "Must never break", "Out of scope")


def section_lines(text, heading):
    m = re.search(rf"^##[ \t]+{re.escape(heading)}[ \t]*$(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
    return None if m is None else [line.rstrip() for line in m.group(1).splitlines() if line.strip()]


def spec_model(text):
    """What verification and the reviews trust in a change file: its AC entries, acceptance-test rows, must-never-break
    lines and the Out of scope lines that set a requirement aside. Why, Decisions, Failure modes and the rest of Out of
    scope are the record's prose, edited through Review without a notice. A file with none of those sections (an
    intents spec.md) is watched whole."""
    found = {h: section_lines(text, h) for h in WATCHED}
    if all(v is None for v in found.values()):
        return {"whole": [line.rstrip() for line in text.splitlines() if line.strip()]}
    acs, other, current = {}, [], None
    for line in found["Acceptance criteria"] or []:
        m = AC_ENTRY.match(line)
        if m:
            current = m.group(1)
            acs[current] = acs.get(current, "") + line  # a repeated ID keeps both: any change to either shows
        elif current:
            acs[current] += "\n" + line
        else:
            other.append(line)
    return {"acs": acs, "ac_other": other, "rows": found["Acceptance tests"] or [],
            "never": found["Must never break"] or [],
            "aside": sorted(line for line in found["Out of scope"] or [] if SET_ASIDE.search(line))}


def only_added(before, after):
    """True when `after` only adds checks to `before`: new ACs, test rows for new ACs (verify takes an AC's last row,
    so a row added for an AC that had one, or a departure row, can relax it), new must-never-break lines. Nothing
    removed, reworded or set aside. Order doesn't count."""
    from collections import Counter  # noqa: PLC0415
    if not before or not after or set(before) != set(after) or "whole" in after:
        return False
    if after["ac_other"] != before["ac_other"] or after["aside"] != before["aside"]:
        return False
    if any(after["acs"].get(ac) != text for ac, text in before["acs"].items()):
        return False
    if Counter(before["never"]) - Counter(after["never"]):
        return False
    old_rows = Counter(before["rows"])
    if old_rows - Counter(after["rows"]):
        return False
    had_row = {m.group(1) for m in map(TABLE_ROW.match, before["rows"]) if m}
    for line in (Counter(after["rows"]) - old_rows).elements():
        m = TABLE_ROW.match(line)
        if not m or m.group(1) in had_row or m.group(1) in before["acs"] or re.search(
                r"departure\s+D-\d{3,}", m.group(2), re.I):
            return False
    return True


# The reviews' reports (review.md); the folder also holds the diff facts and explorer reports, with no VERDICT
CHECKER_REPORT = r"(?:code-reviewer|security|dependency-audit|ui-reviewer|qa-tester|pr-test-analyzer)-r\d+\.md"


def failed_verdicts(root, name):
    """Review reports of the latest round in .sdlc/.work/findings/<feature>/ whose VERDICT isn't PASS.
    No reports (the in-session flow passes results back as text): nothing to check."""
    folder = os.path.join(root, ".sdlc", ".work", "findings", name)
    try:
        files = [f for f in os.listdir(folder) if re.fullmatch(CHECKER_REPORT, f)]
    except OSError:
        return []
    if not files:
        return []
    rounds = {f: int(re.search(r"-r(\d+)\.md$", f).group(1)) for f in files}
    latest = max(rounds.values())
    failed = []
    for f in sorted(files):
        if rounds[f] != latest:
            continue
        verdicts = re.findall(r"^\W*verdict:\W*(pass|fail)\b", read(os.path.join(folder, f)) or "", re.M | re.I)
        if not verdicts or verdicts[-1].lower() != "pass":
            failed.append(f)
    return failed


def waived(text, failed):
    """The user waived the round these failed reports belong to: a `waived round <N>` deviation (review.md)."""
    n = int(re.search(r"-r(\d+)\.md$", failed[0]).group(1))
    return bool(re.search(rf"^- .*\bwaived round {n}\b", text, re.M | re.I))


def verify_records_disagree(root, name):
    """verify.py's record of its last run against the freshness hook's own copy: a hand-edited, malformed or deleted
    record shows here (both files are agent-writable, so nothing in them is trusted to be well-formed)."""
    def obj(x):
        return x if isinstance(x, dict) else {}
    hook = obj(vf.load(root))
    b = obj(obj(hook.get("verify")).get("last")) if hook.get("feature") == name else {}
    if not b:
        return None
    try:
        with open(os.path.join(root, ".sdlc", ".work", "verify.json"), encoding="utf-8") as f:
            script = json.load(f)
    except (OSError, ValueError):
        script = None
    if not isinstance(script, dict) or script.get("feature") != name or not isinstance(script.get("last"), dict):
        return f"the hook saw a verify run ({b.get('result')}), but verify.json has no record of it"
    a = script["last"]
    if (a.get("tree"), a.get("result")) != (b.get("tree"), b.get("result")):
        return f"verify.json says {a.get('result')}, the hook saw {b.get('result')} (tree {str(b.get('tree'))[:12]})"
    return None


def suite_passed(root, name):
    """A full test run of this feature passed and the code hasn't changed since."""
    fresh = vf.load(root)
    scopes = (fresh.get("scopes") or {}).values() if fresh.get("feature") == name else []
    return (bool(scopes) and all(not s.get("stale") and s.get("last_result") != "fail" for s in scopes)
            and not changed_since_full_run(root, name))


def last_run_failed(root, name):
    fresh = vf.load(root)
    return fresh.get("feature") == name and any(
        s.get("last_result") == "fail" for s in (fresh.get("scopes") or {}).values())


def changed_since_full_run(root, name):
    fresh = vf.load(root)
    if fresh.get("feature") != name:
        return []
    new_tree = vf.worktree_tree(root)
    changed = set()
    for s in (fresh.get("scopes") or {}).values():
        if s.get("stale"):
            changed.add(s.get("last_edit_file") or "(stale)")
        elif s.get("tree") and new_tree:
            changed.update(vf.changed_code_files(root, s["tree"], new_tree) or [])
    return sorted(changed)


ACCEPTED = []  # a mode or skips the user's reply just accepted (config_notice), told to the agent by main


def config_notice(root, saved, replied):
    """A notice when `mode` or `skip` asks for fewer checks than the user accepted (full → advisory, a step newly
    skipped), said even in advisory mode. The record lives where the mode is set (sdlc_scopes.gate_root, which the
    hooks read too); a missing record starts from HEAD's committed config, a malformed one is said and reset to it.
    The user's reply accepts what the notice showed, never what config says by then; a change toward more checks
    becomes the accepted value at once."""
    import sdlc_scopes  # noqa: PLC0415
    gate = sdlc_scopes.gate_root(root) or root
    own = os.path.realpath(gate) == os.path.realpath(root)
    record = saved
    if not own:
        record = sdlc_scopes.read_record(gate, sdlc_scopes.ANCHOR)
    damaged = None
    entry = record.get(sdlc_scopes.CONFIG_KEY)
    if not sdlc_scopes.valid_record(entry):
        if entry is not None:
            damaged = "the trust anchor's record of the accepted mode and skips was damaged; it was reset to the committed config"
        mode, skip = sdlc_scopes.committed(gate)
        entry = record[sdlc_scopes.CONFIG_KEY] = {"mode": mode, "skip": skip, "notices": [],
                                                  "approval": sdlc_scopes.approval_committed(gate)}
    if "approval" not in entry:  # a record from before 3.16: the committed policy is the accepted one
        entry["approval"] = sdlc_scopes.approval_committed(gate)
    if "guards" not in entry:  # likewise the committed guards
        entry["guards"] = sdlc_scopes.guards_committed(gate)
    if "review_budget" not in entry:  # a record from before 3.29: the committed budget is the accepted one
        entry["review_budget"] = sdlc_scopes.budget_committed(gate)
    if "models_top" not in entry:  # likewise the committed top tier
        entry["models_top"] = sdlc_scopes.top_committed(gate)
    if "control_app" not in entry:  # a record from before CLP-FR-014: the committed control app is the accepted one
        entry["control_app"] = sdlc_scopes.app_committed(gate)
    known = [g for g in entry["guards"] if g in sdlc_scopes.GUARDS]  # compared here; the rest kept for the version
    foreign = [g for g in entry["guards"] if g not in sdlc_scopes.GUARDS]  # that knows them (a mixed-version repo)
    want_guards = sdlc_scopes.guards_configured(gate)
    want_mode, want_skip = sdlc_scopes.configured(gate)
    want_approval = sdlc_scopes.approval_configured(gate)
    want_budget = sdlc_scopes.budget_configured(gate)
    want_top = sdlc_scopes.models_configured(gate)["top"]
    want_app = sdlc_scopes.app_configured(gate)
    order = sdlc_scopes.APPROVALS
    if replied:
        shown = entry.pop("shown", None)
        if sdlc_scopes.valid_record(shown):
            entry.update(mode=shown["mode"], skip=list(shown["skip"]), approval=shown.get("approval", entry["approval"]),
                         guards=list(shown.get("guards", known)) + foreign,
                         review_budget=shown.get("review_budget", entry["review_budget"]),
                         models_top=shown.get("models_top", entry["models_top"]),
                         control_app=shown.get("control_app", entry["control_app"]))
            ACCEPTED.append(shown)  # said to the agent now: the session status line was built at its start
        entry["notices"] = []
        notice = None
    else:
        relaxed = []
        if entry["mode"] == "full" and want_mode == "advisory":
            relaxed.append("mode: full → advisory (no hook gates anything)")
        added = sorted(set(want_skip) - set(entry["skip"])) if entry["mode"] == want_mode == "full" else []
        if added:
            relaxed.append(f"skip: now skips {', '.join(added)}")
        if order.index(want_approval) < order.index(entry["approval"]):
            relaxed.append(f"approval: {entry['approval']} → {want_approval} (fewer plans wait for your approval)")
        dropped = sorted(set(known) - set(want_guards))
        if dropped:
            relaxed.append(f"guards: turns off {', '.join(sdlc_scopes.guard_name(g) for g in dropped)}")
        if want_budget > entry["review_budget"]:  # longer than the one in force, even below the default
            relaxed.append(f"review_budget: {entry['review_budget']} s → {want_budget} s (commands in Review run longer)")
        if want_top == "session" and entry["models_top"] != "session":
            relaxed.append(f"models: top tier {entry['models_top']} → session (reviews run on the session's model, "
                           "which may be below it)")
        if want_app != entry["control_app"]:  # either way: it moves where plan and queue approvals come from
            relaxed.append(f"control_app: {entry['control_app'] or 'none'} → {want_app or 'none'} (who records "
                           "plan and queue approvals)")
        if not relaxed:
            if (want_mode, want_skip, want_approval, want_guards, want_budget, want_top) != (
                    entry["mode"], sorted(entry["skip"]), entry["approval"], sorted(known), entry["review_budget"],
                    entry["models_top"]):
                entry.update(mode=want_mode, skip=want_skip, approval=want_approval, guards=want_guards + foreign,
                             review_budget=want_budget, models_top=want_top)
            entry.pop("shown", None)
            entry["notices"] = []
            notice = None
        else:
            notice = "; ".join(relaxed) + " (.sdlc/config.json)"
            entry["shown"] = {"mode": want_mode, "skip": want_skip, "approval": want_approval, "guards": want_guards,
                              "review_budget": want_budget, "models_top": want_top, "control_app": want_app}
            fresh = notice not in entry.get("notices", [])
            entry["notices"] = [notice]
            notice = notice if fresh else None
    if not own:  # unwritten: the next look starts from HEAD again, so a relaxation still waits (fail closed)
        sdlc_scopes.write_record(gate, sdlc_scopes.ANCHOR, record)
    return "; ".join(n for n in (damaged, notice) if n) or None


def accept(anchor):
    """The user has seen the notices: what they flagged becomes the new anchor."""
    anchor["fields"] = anchor.get("fields_seen", anchor.get("fields", {}))
    for seen, ok in (("baseline_seen", "baseline_ok"), ("commands_seen", "commands_ok"), ("spec_seen", "spec"),
                     ("spec_model_seen", "spec_model"), ("untested_seen", "untested_ok"), ("lock_seen", "lock")):
        if seen in anchor:
            anchor[ok] = anchor[seen]
    anchor["notices"] = []


def main():
    data = json.load(sys.stdin)
    event = data.get("hook_event_name")
    root = vf.project_root(data.get("cwd"))
    if not root or event not in ("Stop", "UserPromptSubmit", "PostToolUse"):
        return
    if event == "UserPromptSubmit" and not user_answer.from_user(data):
        return  # a background task's notice: it tells the agent nothing and accepts nothing
    replied = event == "UserPromptSubmit" or bool(user_answer.answered(root, data, HEADER))
    if event == "PostToolUse" and not replied:
        return
    corrupt = False
    import sdlc_scopes  # noqa: PLC0415
    try:
        saved = sdlc_scopes.read_repo_json(root, STATE)  # never a FIFO (it would hang), never through a link
        corrupt = not isinstance(saved, dict) or not all(
            isinstance(v, dict) and isinstance(v.get("notices", []), list) and isinstance(v.get("fields", {}), dict)
            for v in saved.values())  # an entry of another shape would end the hook unheard further down
    except FileNotFoundError:
        saved = {}
    except (OSError, ValueError):
        corrupt = True
    if corrupt:  # its own record was damaged: start over, but say so
        saved = {}
    pending = saved.pop(ASK, None)
    if event == "UserPromptSubmit" and isinstance(pending, dict) and isinstance(pending.get("msg"), str):
        # The prompt right after a notice: the agent hears of it now and asks; this prompt accepts nothing
        sdlc_scopes.write_record(root, STATE, saved)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": (
            f"sdlc trust anchor, from the last stop: {printable(pending['msg'])} Before the user's request, tell "
            f"them what changed and why, then ask with AskUserQuestion, header `{HEADER}`, without `answers` (options "
            "such as Accept, Undo it); don't undo or redo it on your own. Their answer, or their next message, "
            "accepts it. In an --autopilot session no one can answer: say what changed; don't ask.")}}))
        return
    relaxed = config_notice(root, saved, replied)
    advisory = sdlc_scopes.advisory(sdlc_scopes.gate_root(root) or root)
    features, left, finished = {}, [], {}
    seen = set()
    located = sdlc_layout.features(root)
    known = saved.pop(DONE, None)
    known = known.get("names") if isinstance(known, dict) and isinstance(known.get("names"), list) else None
    for name, f in ({} if advisory else located).items():  # advisory: only the mode change is said
        text = read(os.path.join(root, f["state"])) or ""
        seen.add(name)
        # the guards' one rule (sdlc_layout.is_active): `active - paused`, or a second Status line, is anchored too
        status = "active" if sdlc_layout.is_active(text) else (field(text, "Status") or "").lower()
        was = saved.get(name, {})
        if status == "active" and (sdlc_layout.PROCESS_RE.search(text) or was.get("status") == "active"):
            features[name] = text  # a current feature, or one already anchored (so a changed Process: line shows)
        elif was.get("status") == "active":
            # Leaving active switches the model router and freshness hook off for it, so it's shown; finishing
            # is the one normal way out, from Ship on (Ship can be reached and finish between two Stops)
            if status != "done" or max(stage(text) or 0, was.get("stage") or 0) < sdlc_layout.SHIP:
                left.append(f"{name}: Status: active → {status or 'missing'} at Stage {was.get('stage')}")
                was["status"] = status
            else:  # finished since the last Stop: what changed in that stretch is checked once more, then never
                features[name], finished[name] = text, True
        elif status == "done" and name not in saved and event == "Stop" and known is not None \
                and name not in known and sdlc_layout.PROCESS_RE.search(text):
            # Never seen active: begun and finished between two Stops, so nothing above ever checked it
            if not suite_passed(root, name):
                left.append(f"{name}: begun and finished since the last stop without a passing full test run")
    if event == "Stop" and not advisory:  # the finished features known so far; the first Stop takes them as history
        saved[DONE] = {"names": sorted(n for n, f in located.items() if n not in saved and (
            field(read(os.path.join(root, f["state"])) or "", "Status") or "").lower() == "done")}
    for name, was in saved.items():
        if advisory or name == sdlc_scopes.CONFIG_KEY:
            continue
        if was.get("status") == "active" and name not in seen:
            left.append(f"{name}: its state.md was removed while active")
            was["status"] = "removed"
    if replied:
        for name, anchor in saved.items():
            if anchor.get("notices") and name != sdlc_scopes.CONFIG_KEY:
                accept(anchor)
        for name in finished:
            saved[name]["status"] = "done"
    else:
        new, shown = list(left) + ([relaxed] if relaxed else []), []
        for name, text in features.items():
            anchor = saved.setdefault(name, {})
            anchor["status"] = "done" if name in finished else "active"
            stricter_now = []
            notices = check(root, name, text, anchor, stricter_now)
            shown += [f"{name}: {n}" for n in stricter_now]
            anchor["fields_seen"] = {f: field(text, f) for f in FIELDS}
            fresh = [n for n in notices if n not in anchor.get("notices", [])]
            anchor["notices"] = notices
            new += [f"{name}: {n}" for n in fresh]
        if corrupt:
            new.append("the trust anchor's own record (.sdlc/.work/trust-anchor.json) was damaged and was reset")
        new, shown = [printable(n) for n in new], [printable(n) for n in shown]  # values come from agent-written files
        if shown and not new:
            print(json.dumps({"systemMessage": "Stricter process: " + "; ".join(shown) + "."}))
        if new:  # said, never blocked: the next prompt carries it to the agent, which asks
            msg = "Verification anchors changed: " + "; ".join(new + shown) + "."
            if isinstance(pending, dict) and isinstance(pending.get("msg"), str):
                msg = pending["msg"] + " " + msg  # an earlier stop's, still not carried to the agent
            if os.environ.get("SDLC_AUTOPILOT") and not data.get("stop_hook_active"):
                # autopilot.py --queue's headless session: no one sees the label, and no prompt follows, so the
                # agent hears of it now, records it as the open question and ends (CLP-FR-008)
                print(json.dumps({"decision": "block", "systemMessage": "⚠ " + msg, "reason": msg + " In this "
                                  "--autopilot session no one can answer: say what changed and end; don't ask."}))
            else:
                saved[ASK] = {"msg": msg}
                print(json.dumps({"systemMessage": "sdlc needs your OK: " + msg + " When you reply, Claude explains "
                                  "it and asks first."}))
        elif isinstance(pending, dict):
            saved[ASK] = pending  # not carried yet: a Stop with nothing new keeps it for the next prompt
    written = sdlc_scopes.write_record(root, STATE, saved)  # a fresh file swapped in: never through a FIFO or a link
    if ACCEPTED and written and event in ("UserPromptSubmit", "PostToolUse"):
        # what the hooks now enforce (config as it is, as far as accepted), not what the notice showed
        mode, skip = sdlc_scopes.effective(sdlc_scopes.gate_root(root) or root)
        said = ("advisory: no sdlc hook, gate or flow applies; use the skills and agents on request"
                if mode == "advisory" else f"full, skip {', '.join(skip)}" if skip else "full, nothing skipped")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext":
                          f"sdlc: the user accepted the repo's mode, skips, approval policy and guards; they are now {said}; plan "
                          f"approval {sdlc_scopes.approval(sdlc_scopes.gate_root(root) or root)}; guards "
                          f"{', '.join(sdlc_scopes.guard_name(g) for g in sdlc_scopes.guards(sdlc_scopes.gate_root(root) or root)) or 'none'}; "
                          f"Review's command budget {sdlc_scopes.review_budget(sdlc_scopes.gate_root(root) or root)} s."}}))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        main()
    except Exception:
        pass
    sys.exit(0)
