"""Spec 14, Review round 2's findings, each as the class it named: the row a feature owns read by the status's closed
grammar (R2-H1), Ship's `done` silent for a feature with no row whatever the queue holds (R2-M1), `set` never blocking
(R2-L4), the lock taken over and released only as its own (R2-L3, SEC2-04), an approval for the request the question
showed (SEC2-01), no plan approval from a headless queue session (SEC2-02), recorded PRs read in their own repo and
this repo's open PR always counted (R2-M2, SEC2-03), and a workbench's own merge commit required here (R2-L1)."""
import json
import os
import subprocess
import sys
import time
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ask_user_question

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
sys.path.insert(0, HOOKS)
import intake  # noqa: E402
import test_closed_loop_review_fixes as fixes  # noqa: E402

Case, state = fixes.Case, fixes.state

INTAKE = os.path.join(PLUGIN_ROOT, "scripts", "intake.py")
OBSERVE = os.path.join(PLUGIN_ROOT, "scripts", "observe.py")
STATE_PY = os.path.join(PLUGIN_ROOT, "scripts", "state.py")


def queue(*rows):
    return intake.template().replace("|---|---|---|---|---|---|", "|---|---|---|---|---|---|\n" + "\n".join(rows))


def dialog(root, question, header, options, answer, use_id, env):
    ask_user_question(root, "plan_approval.py", [(question, answer)], header, options, use_id, env=env)


class RowOwnerTest(Case):
    def test_only_the_status_shape_names_the_feature(self):
        self.write(".sdlc/queue.md", queue(
            "| Q-001 | a | todo:a | S | low | dropped: covered by 2026-12-05-m-export-csv |",
            "| Q-002 | b | todo:b | S | low | blocked: another feature 2026-12-10-m-foo is still active (2026-12-12-s-q2-bar) |",
            "| Q-003 | c | todo:c | S | low | new |"))
        before = self.read(".sdlc/queue.md")
        for feature in ("2026-12-05-m-export-csv", "2026-12-10-m-foo", "2026-12-12-s-q2"):
            self.assertEqual(self.py(INTAKE, "done", feature), (0, {"ok": True, "id": None}), feature)
        self.assertEqual(self.read(".sdlc/queue.md"), before)
        self.assertEqual(self.py(INTAKE, "done", "2026-12-12-s-q2-bar")[1]["id"], "Q-002")
        self.assertEqual(self.py(INTAKE, "done", "2026-12-12-s-q2-bar")[1]["id"], "Q-002")  # again: unchanged
        self.write(".sdlc/queue.md", queue("| Q-004 | d | todo:d | S | low | started: 2026-12-12-s-q4-x |",
                                           "| Q-005 | e | todo:e | S | low | done: 2026-12-12-s-q4-x |"))
        code, out = self.py(INTAKE, "done", "2026-12-12-s-q4-x")
        self.assertEqual(code, 1, out)  # two rows: never the first in file order
        self.assertIn("one row", out["error"])

    def test_done_is_silent_for_a_feature_with_no_row_whatever_the_queue_holds(self):
        self.write(".sdlc/queue.md", queue("| q-003 | hand edited | todo:h | S | low | new |",
                                           "| Q-001 | twice | todo:x | S | low | new |",
                                           "| Q-001 | twice | todo:y | S | low | new |"))
        self.write(intake.LOCK, "someone-else")  # a writer holding the lock right now
        started = time.monotonic()
        self.assertEqual(self.py(INTAKE, "done", "2026-12-12-s-plain"), (0, {"ok": True, "id": None}))
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(self.read(intake.LOCK), "someone-else")

    def test_set_never_blocks_a_row(self):
        self.write(".sdlc/queue.md", queue("| Q-001 | a | todo:a | S | low | started: 2026-12-12-s-q1-a |"))
        code, out = self.py(INTAKE, "set", "Q-001", "blocked: no one to ask")
        self.assertEqual(code, 1, out)
        self.assertIn("intake.py block", out["error"])
        self.assertEqual(self.py(INTAKE, "set", "Q-001", "dropped: not needed")[0], 0)

    def test_the_lock_is_taken_over_when_stale_and_released_only_as_its_own(self):
        self.write(".sdlc/queue.md", intake.template())
        self.write(intake.LOCK, "crashed-writer")
        old = time.time() - 120
        os.utime(self.path(intake.LOCK), (old, old))
        code, out = self.py(INTAKE, "add", "--request", "a", "--source", "s1", "--size", "S", "--priority", "low")
        self.assertEqual((code, out.get("id")), (0, "Q-001"), out)
        self.assertFalse(os.path.exists(self.path(intake.LOCK)))
        self.assertEqual([n for n in os.listdir(self.path(".sdlc/.work")) if n.startswith("queue.lock")], [])
        with intake.locked(self.root):
            self.write(intake.LOCK, "taken-over")  # ours went stale and another writer took it
        self.assertEqual(self.read(intake.LOCK), "taken-over")


class ApprovalShowsTheRowTest(Case):
    def test_approve_counts_only_for_the_request_the_question_showed(self):
        self.py(INTAKE, "add", "--request", "Delete the | old exports", "--source", "gh-1", "--size", "S",
                "--priority", "low")
        env = {"PYTHONUTF8": "1"}
        dialog(self.root, "Approve Q-001: Fix the typo in README?", "Approve item", ["Approve", "Leave it"], "Approve",
               "toolu_a", env)
        self.assertEqual(self.store(), {})
        dialog(self.root, "Approve Q-001: delete the |  old exports?", "Approve item", ["Approve", "Leave it"],
               "Approve", "toolu_b", env)
        self.assertEqual(self.store()["Q-001"]["by"], "dialog")

    def test_a_headless_queue_session_records_no_plan_approval(self):
        self.write_config(approval="ml")
        p = subprocess.run([sys.executable, STATE_PY, "--root", self.root, "new", "login", "--track", "M", "--risk",
                            "low", "--footprint", "1", "--task", "Build it | AC-001 | a.py"], capture_output=True,
                           encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        dialog(self.root, "Approve the plan for login?", "Approve plan", ["Approve", "Change something"], "Approve",
               "toolu_h", {"PYTHONUTF8": "1", "SDLC_AUTOPILOT": "1"})
        self.assertEqual(self.store(), {})
        dialog(self.root, "Approve the plan for login?", "Approve plan", ["Approve", "Change something"], "Approve",
               "toolu_o", {"PYTHONUTF8": "1"})  # the owner's own session: as before
        self.assertEqual(self.store()["login"]["by"], "dialog")


class RecordedPrTest(Case):
    F = fixes.ObserveFixesTest.F
    merged_repo = fixes.ObserveFixesTest.merged_repo

    def test_recorded_prs_are_read_in_their_repo_and_an_open_branch_pr_counts(self):
        merge = self.merged_repo()
        data = self.read_json("gh.json")
        url = "https://github.com/o/r/pull/9"
        data["views"] = {url: {"state": "MERGED", "url": url, "mergeCommit": {"oid": merge},
                               "mergedAt": "2026-12-02T00:00:00Z"}}
        # a bare number for a repo that isn't cloned: can't tell which repo's PR it is
        self.write(f".sdlc/{self.F}/state.md", state(self.F, extra="\n## PRs\n- api: 12\n"))
        self.gh(data)
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 1, out)
        self.assertIn("bare number", out["error"])
        # a recorded merged PR, while this repo's branch PR is still open: in flight, not merged
        self.write(f".sdlc/{self.F}/state.md", state(self.F, extra=f"\n## PRs\n- (workbench): {url}\n"))
        data["prs"] = [dict(data["prs"][0], state="OPEN", url="u-open", mergeCommit=None)]
        self.gh(data)
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 1, out)
        self.assertIn("isn't merged", out["error"])
        self.assertEqual(self.py(OBSERVE, "due")[1]["due"], [])
        # the workbench's own PR merged on GitHub, its merge commit not fetched here: refused, never inconclusive
        data["prs"] = []
        data["views"][url]["mergeCommit"] = {"oid": "f" * 40}
        self.gh(data)
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 1, out)
        self.assertIn("fetch the default branch first", out["error"])


class NoPrStepTest(Case):
    def test_a_repo_with_no_remote_runs_the_queue_without_gh(self):
        from test_closed_loop_autopilot import STUB
        os.remove(self.path("bin/gh"))  # no gh at all: a repo with no remote never needs it
        if os.path.exists(self.path("bin/gh.cmd")):
            os.remove(self.path("bin/gh.cmd"))
        stub = self.write("bin/claude.py", STUB)
        if os.name == "nt":
            self.write("bin/claude.cmd", f'@"{sys.executable}" "{stub}" %*\n')
        else:
            self.write("bin/claude", f'#!/bin/sh\nexec "{sys.executable}" "{stub}" "$@"\n')
            os.chmod(self.path("bin/claude"), 0o755)
        self.git("init", "-q")
        text = queue("| Q-001 | Old | todo:o | S | low | done: 2026-12-01-m-q1-old |",
                     "| Q-002 | Next | todo:n | S | normal | approved |")
        self.write(".sdlc/queue.md", text)
        row = {r["id"]: r for r in intake.rows(text)}["Q-002"]
        self.write(".sdlc/.work/approvals.json", json.dumps({"Q-002": {"by": "dialog", "at": "x",
                                                                        "row": intake.digest(row)}}))
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "autopilot.py"), "--root", self.root,
                            "--queue"], capture_output=True, encoding="utf-8",
                           env=self.env(STUB_LOG=self.path("log"), STUB_MODE="ship", STUB_ROOT=self.root))
        out = json.loads(p.stdout)
        self.assertEqual((p.returncode, out["ran"]), (0, ["Q-002"]), out)


if __name__ == "__main__":
    unittest.main()
