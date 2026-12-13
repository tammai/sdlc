#!/usr/bin/env python3
"""sdlc autopilot: run a feature's backlog one fresh headless Claude Code session per slice.

For a backlog too long for one session. Each slice runs as `claude -p "/sdlc:start B<n> --autopilot"`; after the last
slice, one more session runs feature close, which ends at Ship (Stage 4): the PR open, or the branch ready without a remote. State is read
from backlog.md, the feature's state file and the trust anchor between runs, never from the sessions' output.
Stops when:
  - a trust-anchor notice is open (a new -p prompt would accept it without the user seeing it)
  - the feature isn't `Status: active` any more
  - a slice is `blocked: <reason>`, or nothing is ready while slices remain. A slice blocked by a spec question
    (spec 03 S10) doesn't stop it while others are ready: each loop first resolves the questions whose criterion the
    lock now shows amended (`state.py questions`), and with nothing else ready it stops waiting on them
  - a run exits non-zero, or leaves its slice's status unchanged (it would loop)
  - feature close ends anywhere but Stage 4 (it stopped on a failed gate)
Passes no permission-bypass flag; `--permission-mode` is handed to claude as given (without it or an allowlist,
a headless session can't edit files or run commands). Claude Code only.
Usage: python3 autopilot.py [--root DIR] [--permission-mode MODE] FEATURE
       python3 autopilot.py [--root DIR] [--permission-mode MODE] --queue
Prints one JSON object: {"stopped": <reason>, "ran": [...]}; exit 0 only once feature close has run.
--queue (spec 14, CLP-FR-009): runs the queue's approved rows (`intake.py next`: approved in the queue and by the
owner's recorded answer) one at a time, each as `claude -p "/sdlc:start Q-<n> --autopilot"`, until no approved row is
left (exit 0) or it stops (exit 1): a trust-anchor notice is open, a feature is still active, the newest unobserved
`done: <feature>` row's PR (observe.feature_prs: its recorded PRs and this repo's from a branch named after it) is still open, can't be read,
or isn't found in a repo with a PR step (D4: one feature in flight until the owner merges or closes its PR), the item
ends `blocked: <reason>`, or its row is left unchanged; any other error is a stop too, never a traceback. Each
session it starts has SDLC_AUTOPILOT=1, so the plan-approval hook records no queue or dialog plan approval there. `ran` lists the
queue IDs.
Stdlib only, Python 3.9+.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
import backlog  # noqa: E402  (sibling script: backlog table and next-ready choice)
import intake  # noqa: E402  (sibling script: the closed loop's queue)
import sdlc_layout  # noqa: E402  (where the feature's state and documents live)
import state as state_py  # noqa: E402  (sibling script: spec questions resolved against the lock)


class Stop(Exception):
    pass


def read(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise Stop(f"can't read {path}: {e}")


def open_notices(root):
    try:
        with open(os.path.join(root, ".sdlc", ".work", "trust-anchor.json"), encoding="utf-8") as f:
            saved = json.load(f)
    except OSError:
        return []
    except ValueError:
        return ["the trust anchor's record is damaged"]
    if not isinstance(saved, dict):
        return ["the trust anchor's record is damaged"]
    return [f"{name}: {n}" for name, a in saved.items() if isinstance(a, dict) and isinstance(a.get("notices"), list)
            for n in a["notices"]]


def run(root, claude, prompt, mode, env=None):
    cmd = [claude, "-p", prompt] + (["--permission-mode", mode] if mode else [])
    print(f"autopilot: {prompt}", file=sys.stderr, flush=True)
    try:
        code = subprocess.run(cmd, cwd=root, env=env).returncode
    except OSError as e:
        raise Stop(f"couldn't start claude: {e}")
    if code != 0:
        raise Stop(f"claude exited {code} running {prompt}")


def autopilot(root, feature, mode, ran):
    claude = shutil.which("claude")
    if not claude:
        raise Stop("claude isn't on PATH")
    try:
        located = sdlc_layout.features(root)
        where = located[feature] if feature in located else sdlc_layout.paths(root, feature)
    except ValueError as e:
        raise Stop(str(e))
    path = os.path.join(root, where["work"], "backlog.md")
    if not os.path.isfile(path):  # before 2.0: the documents folder
        path = os.path.join(root, where["intents"], "backlog.md")
    state = os.path.join(root, where["state"])
    if not os.path.isfile(path):
        raise Stop(f"no backlog: {path}")
    while True:
        notices = open_notices(root)
        if notices:
            raise Stop("trust-anchor notice open: " + "; ".join(notices))
        if not re.search(r"^Status:\s*active\b", read(state), re.M | re.I):
            raise Stop(f"{feature} isn't active: {state}")
        asked_dir = os.path.join(root, state_py.QUESTIONS)
        backed = state_py.spec_lock.spec_backed_repo(root)  # spec questions exist only in a spec-backed repo
        if backed and (re.search(r"^## Spec questions\s*$", read(state), re.M) or any(  # a feature that asked one
                n.startswith(f"{feature}-SQ-") for n in (os.listdir(asked_dir) if os.path.isdir(asked_dir) else ()))):
            try:
                state_py.run(argparse.Namespace(root=root, feature=feature, cmd="questions"))
            except Exception as e:  # one JSON object, never a traceback
                raise Stop(f"spec questions not checked: {type(e).__name__}: {e}")
        rows = backlog.slices(read(path))
        if not rows:
            raise Stop(f"no table with ID, Deps and Status columns in {path}")
        # IDs go into a command line (through a .cmd shim on Windows): only B<n> ever reaches it
        bad = [r["id"] for r in rows if not re.fullmatch(r"B\d+", r["id"])]
        if bad:
            raise Stop("slice IDs must be B<n>: " + ", ".join(bad))
        asked = [f"{r['id']} {r['status']}" for r in rows
                 if backed and r["status"].startswith("blocked: spec question")]
        blocked = [f"{r['id']} {r['status']}" for r in rows
                   if r["status"].startswith("blocked") and f"{r['id']} {r['status']}" not in asked]
        if blocked:
            raise Stop("blocked: " + "; ".join(blocked))
        if all(backlog.is_done(r) for r in rows):
            run(root, claude, "/sdlc:start --autopilot", mode)
            ran.append("feature close")
            # claude exits 0 when a session ends normally, also one that stopped on a failed gate: read the state
            stages = re.findall(r"^Current:\s*(Stage\s*\d+)", read(state), re.M | re.I)
            if not stages or not re.fullmatch(rf"Stage\s*{sdlc_layout.SHIP}", stages[-1], re.I):
                raise Stop(f"feature close stopped at {stages[-1] if stages else 'an unknown stage'}: see {state}")
            return "feature close ran: the branch is kept; say merge or PR to go further"
        slice_id = backlog.next_slice(rows)
        if not slice_id:
            raise Stop("waiting on spec questions: " + "; ".join(asked) if asked else "no slice is ready")
        before = next(r["status"] for r in rows if r["id"] == slice_id)
        run(root, claude, f"/sdlc:start {slice_id} --autopilot", mode)
        ran.append(slice_id)
        after = next((r["status"] for r in backlog.slices(read(path)) if r["id"] == slice_id), None)
        if after == before:
            raise Stop(f"{slice_id} is still {before} after its run")


def no_pr_step(root):
    """The repo has no PR step (config `skip` lists `pr`, or no git remote): a shipped item then has no PR to wait for."""
    import observe  # noqa: PLC0415
    import sdlc_scopes  # noqa: PLC0415
    return "pr" in sdlc_scopes.skipped(sdlc_scopes.gate_root(root) or root) or observe.no_remote(root)


def open_prs(root, rows):
    """`<feature> PR <url> is open` when the newest `done: <feature>` row not yet observed (the highest Q-<n>) has an
    open PR (its recorded PRs, and this repo's PRs from a branch named after it: observe.feature_prs). Only that one
    is read, one lookup per loop: the queue starts an item only once the one before it is merged or closed (D4), so an
    older shipped row is past its PR. Raises Stop when that can't be told (gh missing or failing, or no PR found in a
    repo with a PR step), since an unknown PR could be one in flight."""
    import observe  # noqa: PLC0415  (sibling script: the one reader of a feature's PRs and its observed event)
    shipped = [(intake.number(r["id"]) or 0, m.group(1)) for r in rows
               for m in [re.fullmatch(rf"done: ({intake.FEATURE})", r["status"].strip())] if m]
    shipped = [s for s in shipped if not observe.observed(root, s[1])]
    if not shipped:
        return []
    feature = max(shipped)[1]
    if no_pr_step(root) and not observe.recorded_prs(root, feature):
        return []  # no PR step and none recorded: nothing to wait for, and no gh call
    try:
        prs = observe.feature_prs(root, feature)
    except observe.Refused as e:
        raise Stop(f"can't tell whether {feature}'s PR is merged: {e}")
    if not prs and not no_pr_step(root):
        raise Stop(f"can't find {feature}'s PR (none recorded with state.py pr, none from a branch named after "
                   "it): merge or record it, then run the queue again")
    return [f"{feature} PR {pr.get('url')} is open" for pr in prs if pr["state"] == "OPEN"]


def queue_run(root, mode, ran):
    claude = shutil.which("claude")
    if not claude:
        raise Stop("claude isn't on PATH")
    while True:
        notices = open_notices(root)
        if notices:
            raise Stop("trust-anchor notice open: " + "; ".join(notices))
        active = [name for name, _ in sdlc_layout.active(root)]
        if active:
            raise Stop("a feature is in flight (one at a time): " + ", ".join(active) + " is active")
        try:
            text = intake.read_queue(root)
            if text is None:
                raise Stop(f"no queue: {intake.queue_rel(root)}")
            waiting = open_prs(root, intake.rows(text))
            if waiting:
                raise Stop("waiting for the owner's merge: " + "; ".join(waiting))
            row = intake.next_row(root)["next"]
        except intake.Refused as e:
            raise Stop(str(e))
        if row is None:
            return "no approved row in the queue"
        qid = row["id"]
        if not intake.ID_RE.fullmatch(qid):  # only Q-<n> ever reaches the command line
            raise Stop(f"queue IDs must be Q-<n>: {qid}")
        run(root, claude, f"/sdlc:start {qid} --autopilot", mode, env=dict(os.environ, SDLC_AUTOPILOT="1"))
        ran.append(qid)
        try:
            after = intake.find(intake.read_queue(root) or "", qid)["status"].strip()
        except intake.Refused as e:
            raise Stop(f"{qid} after its run: {e}")
        if after.lower() == "approved":
            raise Stop(f"{qid} is still approved after its run (its row unchanged)")
        if after.lower().startswith("blocked"):
            raise Stop(f"{qid} {after}")


class Parser(argparse.ArgumentParser):
    def error(self, message):  # usage errors are one JSON object too
        print(json.dumps({"stopped": f"usage: {message}", "ran": []}))
        sys.exit(2)


def main(argv=None):
    ap = Parser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--permission-mode")
    ap.add_argument("--queue", action="store_true", help="run the queue's approved rows one at a time (spec 14)")
    ap.add_argument("feature", nargs="?")
    a = ap.parse_args(argv)
    if a.queue and a.feature:
        ap.error("--queue takes no feature")
    if not a.queue and not a.feature:
        ap.error("the following arguments are required: feature")
    ran = []
    try:
        if a.queue:
            stopped = queue_run(os.path.abspath(a.root), a.permission_mode, ran)
        else:
            stopped = autopilot(os.path.abspath(a.root), a.feature, a.permission_mode, ran)
        print(json.dumps({"stopped": stopped, "ran": ran}))
        return 0
    except Stop as e:
        print(json.dumps({"stopped": str(e), "ran": ran}))
    except KeyboardInterrupt:
        print(json.dumps({"stopped": "interrupted", "ran": ran}))
    except Exception as e:  # --queue only: never a traceback (a feature's run keeps what it always did)
        if not a.queue:
            raise
        print(json.dumps({"stopped": f"{type(e).__name__}: {e}", "ran": ran}))
    return 1


if __name__ == "__main__":
    sys.exit(main())
