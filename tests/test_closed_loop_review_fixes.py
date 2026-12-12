"""Spec 14, Review round 1's findings, each as the class it named: queue text off the command line (SEC-01), an approval
bound to the canonical ID and the row the owner saw (SEC-08, SEC-02), Ship's row matched only by the feature's name
(H3), the queue lock and its table checks (M4, L3), the hook's queue read where intake.py reads it (M3, SEC-07, L1,
SEC-06), a feature's PRs from its record or this repo's branch (H1, SEC-03), observe's merge check (M1), the issue
reopened (H2), one-line evidence (SEC-09, M2) and signal ids (SEC-04)."""
import json
import os
import subprocess
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
sys.path.insert(0, HOOKS)
import intake  # noqa: E402

INTAKE = os.path.join(PLUGIN_ROOT, "scripts", "intake.py")
OBSERVE = os.path.join(PLUGIN_ROOT, "scripts", "observe.py")
AUTOPILOT = os.path.join(PLUGIN_ROOT, "scripts", "autopilot.py")
HOOK = [sys.executable, os.path.join(HOOKS, "plan_approval.py")]
STORE = ".sdlc/.work/approvals.json"
GH = r'''import json, os, sys
args = sys.argv[1:]
data = json.load(open(os.environ["GH_DATA"], encoding="utf-8"))
if args[:2] == ["pr", "list"]:
    head = args[args.index("--head") + 1] if "--head" in args else None
    print(json.dumps([p for p in data.get("prs", []) if head is None or p.get("headRefName") == head])); sys.exit(0)
if args[:2] == ["pr", "view"]:
    print(json.dumps(data["views"][args[-1]])); sys.exit(0)
if args[:2] == ["run", "list"]:
    if data.get("run_error"):
        sys.stderr.write(data["run_error"]); sys.exit(1)
    print(json.dumps(data.get("runs", {}).get(args[args.index("--commit") + 1], []))); sys.exit(0)
if args[:2] == ["issue", "view"]:
    print(json.dumps(data["issue"])); sys.exit(0)
if args[:1] == ["api"]:
    print(json.dumps(data.get("events", []))); sys.exit(0)
sys.exit(1)
'''


def state(name, status="done", extra=""):
    return f"# {name}\nStatus: {status}\nProcess: 3\nCurrent: Stage 4 – Ship\n\n## Gate log\n-\n{extra}"


class Case(ProjectTestCase):
    def setUp(self):
        super().setUp()
        os.makedirs(self.path(".sdlc"))
        stub = self.write("bin/gh.py", GH)
        if os.name == "nt":
            self.write("bin/gh.cmd", f'@"{sys.executable}" "{stub}" %*\n')
        else:
            self.write("bin/gh", f'#!/bin/sh\nexec "{sys.executable}" "{stub}" "$@"\n')
            os.chmod(self.path("bin/gh"), 0o755)
        self.gh({})

    def gh(self, data):
        self.write("gh.json", json.dumps(data))

    def env(self, **extra):
        return dict(os.environ, PATH=self.path("bin") + os.pathsep + os.environ["PATH"], GH_DATA=self.path("gh.json"),
                    **extra)

    def py(self, script, *args, root=None):
        p = subprocess.run([sys.executable, script, "--root", root or self.root, *args], capture_output=True,
                           encoding="utf-8", env=self.env())
        return p.returncode, json.loads(p.stdout)

    def store(self):
        return self.read_json(STORE) if os.path.exists(self.path(STORE)) else {}

    def approve(self, qid, root=None):
        """The owner's typed approval, through the hook."""
        run_hook(HOOK, {"hook_event_name": "UserPromptSubmit", "cwd": root or self.root, "prompt": f"approve {qid}"},
                 root or self.root, {"PYTHONUTF8": "1"})


class QueueFixesTest(Case):
    def test_rows_come_from_a_file_and_keep_shell_text_verbatim(self):
        hostile = "Fix the crash in `parse_args` and $(touch pwned) on empty input"
        rows = self.write("rows.json", json.dumps([
            {"request": hostile, "source": "gh-7", "size": "s", "priority": "High", "reason": "users hit it"},
            {"request": "Tidy docs", "source": "todo:abc", "size": "S", "priority": "low"}]))
        code, out = self.py(INTAKE, "add", "--rows", rows)
        self.assertEqual((code, out["ids"]), (0, ["Q-001", "Q-002"]), out)
        self.assertIn(hostile, self.read(".sdlc/queue.md"))
        self.assertFalse(os.path.exists(self.path("pwned")))
        bad = self.write("bad.json", json.dumps([{"request": "a", "source": "x y", "size": "S", "priority": "low"}]))
        code, out = self.py(INTAKE, "add", "--rows", bad)  # all or none
        self.assertEqual(code, 1, out)
        self.assertEqual(len(intake.rows(self.read(".sdlc/queue.md"))), 2)
        code, out = self.py(INTAKE, "add", "--rows", rows, "--request", "x")
        self.assertEqual(code, 2, out)
        # the instructions never put that text on a command line
        for rel in ("commands/intake.md", "commands/start.md", "skills/orchestrator/SKILL.md"):
            with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
                text = f.read()
            self.assertNotIn('--request "', text, rel)
            self.assertNotIn('"blocked: <reason>"', text, rel)
            self.assertIn("add --rows" if rel.startswith("commands/intake") else "--reason-file", text, rel)

    def test_an_approval_holds_for_the_canonical_id_and_the_row_the_owner_saw(self):
        self.write(".sdlc/queue.md", intake.template())
        self.py(INTAKE, "add", "--request", "Fix export", "--source", "gh-1", "--size", "S", "--priority", "normal")
        self.approve("Q-001")
        self.assertEqual(self.py(INTAKE, "set", "Q-001", "approved")[0], 0)
        self.assertEqual(self.py(INTAKE, "next")[1]["next"]["id"], "Q-001")
        # the row edited after the approval: it no longer counts
        self.write(".sdlc/queue.md", self.read(".sdlc/queue.md").replace("Fix export", "Delete the database"))
        self.assertIsNone(self.py(INTAKE, "set", "Q-001", "approved")[1].get("status"))
        self.assertIsNone(self.py(INTAKE, "next")[1]["next"])
        # a lowercase row ID never reads a feature's plan approval (`q-001` is a feature name)
        self.write(".sdlc/queue.md", self.read(".sdlc/queue.md").replace("| Q-001 |", "| q-001 |"))
        self.write(STORE, json.dumps({"q-001": {"by": "typed", "at": "x"}}))
        code, out = self.py(INTAKE, "start", "Q-001", "2026-12-12-s-q1-x")
        self.assertEqual(code, 1, out)
        self.assertIn("exactly Q-<n>", out["error"])
        self.assertIn("q-001", self.store())  # the feature's approval not spent
        # two rows with one ID: refused, never the first or the best-ranked
        self.write(".sdlc/queue.md", intake.template().replace("|---|---|---|---|---|---|",
                   "|---|---|---|---|---|---|\n| Q-001 | a | s1 | S | low | approved |\n| Q-001 | b | s2 | S | high | approved |"))
        code, out = self.py(INTAKE, "next")
        self.assertEqual(code, 1, out)
        self.assertIn("twice", out["error"])

    def test_ship_marks_only_the_row_that_names_the_feature(self):
        self.write(".sdlc/queue.md", intake.template().replace("|---|---|---|---|---|---|",
                   "|---|---|---|---|---|---|\n| Q-005 | Fix 42 | gh-42 | S | normal | blocked: plan approval |\n"
                   "| Q-006 | Add q6 | todo:a | S | normal | started: 2026-12-01-m-q6-other |"))
        before = self.read(".sdlc/queue.md")
        for feature in ("2026-12-12-s-gh-42-manual", "2026-12-12-s-q6-namesake"):
            code, out = self.py(INTAKE, "done", feature)
            self.assertEqual((code, out), (0, {"ok": True, "id": None}), feature)
        self.assertEqual(self.read(".sdlc/queue.md"), before)
        # block keeps the feature in the row, so the resumed item ships into it by name
        reason = self.write("reason.txt", "plan approval:\nno one to ask $(x)\n")
        code, out = self.py(INTAKE, "block", "Q-006", "2026-12-01-m-q6-other", "--reason-file", reason)
        self.assertEqual(out["status"], "blocked: plan approval: no one to ask $(x) (2026-12-01-m-q6-other)", out)
        self.assertEqual(self.py(INTAKE, "block", "Q-005", "2026-12-12-s-gh-42-manual", "--reason-file", reason)[0], 1)
        self.assertEqual(self.py(INTAKE, "done", "2026-12-01-m-q6-other")[1]["id"], "Q-006")

    def test_the_queue_file_shape_and_the_lock(self):
        self.write(".sdlc/queue.md", "# Queue\n\nno table here\n")
        code, out = self.py(INTAKE, "add", "--request", "a", "--source", "s1", "--size", "S", "--priority", "low")
        self.assertEqual(code, 1, out)
        self.assertIn("no queue table", out["error"])
        self.write(".sdlc/queue.md", "|ID|Request|Source|Size|Priority|Status|\n|---|---|---|---|---|---|\n")
        self.assertEqual(self.py(INTAKE, "add", "--request", "a", "--source", "s1", "--size", "S", "--priority",
                                 "low")[1]["id"], "Q-001")
        self.assertIn("Last ID: Q-001", self.read(".sdlc/queue.md"))
        procs = [subprocess.Popen([sys.executable, INTAKE, "--root", self.root, "add", "--request", f"r{i}", "--source",
                                   f"src{i}", "--size", "S", "--priority", "low"], stdout=subprocess.PIPE,
                                  encoding="utf-8") for i in range(8)]
        ids = [json.loads(p.communicate()[0]).get("id") for p in procs]
        self.assertEqual(len(set(ids)), 8, ids)
        self.assertEqual(len(intake.rows(self.read(".sdlc/queue.md"))), 9)
        self.assertFalse(os.path.exists(self.path(".sdlc/.work/queue.lock")))


class HookFixesTest(Case):
    def setUp(self):
        super().setUp()
        self.py(INTAKE, "add", "--request", "Fix export", "--source", "gh-1", "--size", "S", "--priority", "normal")

    def test_approve_in_any_case_and_nothing_from_a_headless_session(self):
        run_hook(HOOK, {"hook_event_name": "UserPromptSubmit", "cwd": self.root, "prompt": "approve Q-001"},
                 self.root, {"PYTHONUTF8": "1", "SDLC_AUTOPILOT": "1"})
        qs = [{"question": "Approve queue item Q-001?", "header": "Approve item",
               "options": [{"label": "Approve"}, {"label": "Leave it"}]}]
        headless = {"PYTHONUTF8": "1", "SDLC_AUTOPILOT": "1"}
        run_hook([sys.executable, os.path.join(HOOKS, "user_answer.py")],
                 {"hook_event_name": "PreToolUse", "cwd": self.root, "tool_name": "AskUserQuestion",
                  "tool_use_id": "toolu_h", "tool_input": {"questions": qs}}, self.root, headless)
        answers = {"Approve queue item Q-001?": "Approve"}
        run_hook(HOOK, {"hook_event_name": "PostToolUse", "cwd": self.root, "tool_name": "AskUserQuestion",
                        "tool_use_id": "toolu_h", "tool_input": {"questions": qs},
                        "tool_response": {"questions": qs, "answers": answers}}, self.root, headless)
        self.assertEqual(self.store(), {})
        self.approve("Q-001")
        run_hook(HOOK, {"hook_event_name": "UserPromptSubmit", "cwd": self.root, "prompt": "Approve Q-001"},
                 self.root, {"PYTHONUTF8": "1"})
        self.assertEqual(self.store()["Q-001"]["by"], "typed")
        self.assertEqual(self.store()["Q-001"]["row"], intake.digest(intake.rows(self.read(".sdlc/queue.md"))[0]))

    def test_a_nested_repos_queue_is_read_there_and_keyed_by_its_path(self):
        self.git("init", "-q")
        os.makedirs(self.path("app/.sdlc"))
        app = self.path("app")
        self.py(INTAKE, "add", "--request", "App fix", "--source", "gh-9", "--size", "S", "--priority", "low", root=app)
        self.approve("Q-001", root=app)
        self.assertEqual(sorted(self.store()), ["app/Q-001"])  # never the outer repo's Q-001
        self.assertEqual(self.py(INTAKE, "set", "Q-001", "approved")[0], 1)
        self.assertEqual(self.py(INTAKE, "set", "Q-001", "approved", root=app)[0], 0)
        self.assertEqual(self.py(INTAKE, "next", root=app)[1]["next"]["request"], "App fix")


class ObserveFixesTest(Case):
    F = "2026-12-01-m-gh-5-export"

    def merged_repo(self, issue=None, **gh):
        self.git("init", "-q", "-b", "main")
        self.write(f".sdlc/{self.F}/state.md", state(self.F, extra=gh.pop("extra", "")))
        self.write(f".sdlc/{self.F}/change.md", "# Export\n\n## Acceptance tests\n\n| AC | Test | Run |\n|---|---|---|\n"
                   "| AC-001 | t | `python3 -c \"print('ok')\"` |\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "merge")
        merge = self.git("rev-parse", "HEAD")
        data = {"prs": [{"headRefName": self.F, "state": "MERGED", "url": "u1", "mergeCommit": {"oid": merge},
                         "mergedAt": "2026-12-02T00:00:00Z"}],
                "runs": {merge: [{"name": "ci", "status": "completed", "conclusion": "success"}]},
                "issue": issue or {"state": "CLOSED", "comments": []}}
        data.update(gh)
        self.gh(data)
        return merge

    def test_evidence_is_one_line_and_still_queued(self):
        self.merged_repo(run_error="error connecting to api.github.com\ncheck your internet connection or "
                                   "https://githubstatus.com\n| ID | x |")
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 0, out)
        report = self.read(f".sdlc/{self.F}/observe.md")
        rows = [ln for ln in report.splitlines() if ln.startswith("| CI on")]
        self.assertEqual(len(rows), 2, report)
        self.assertTrue(all("githubstatus" in r for r in rows))
        self.assertFalse(any(q.startswith("not queued") for q in out["queued"]), out["queued"])
        self.assertEqual(len([ln for ln in report.splitlines() if ln.startswith(f"- observe:{self.F}#")]), 2)

    def test_the_issue_is_regressed_only_when_reopened_after_the_merge(self):
        self.merged_repo(issue={"state": "OPEN", "comments": []},
                         events=[{"event": "closed", "created_at": "2026-12-01T00:00:00Z"}])
        checks = {c["check"]: c for c in self.py(OBSERVE, "run", self.F)[1]["checks"]}
        self.assertEqual(checks["issue gh-5"]["result"], "inconclusive")
        os.remove(self.path(".sdlc/state/" + self.F + ".events.jsonl"))
        self.merged_repo(issue={"state": "OPEN", "comments": []},
                         events=[{"event": "reopened", "created_at": "2026-12-03T00:00:00Z"}])
        checks = {c["check"]: c for c in self.py(OBSERVE, "run", self.F)[1]["checks"]}
        self.assertEqual(checks["issue gh-5"]["result"], "regressed")

    def test_prs_from_the_record_or_this_repo_and_a_head_that_holds_the_merge(self):
        merge = self.merged_repo()
        data = self.read_json("gh.json")
        # a fork's PR from a same-named branch never counts
        data["prs"] = [dict(data["prs"][0], isCrossRepository=True)]
        self.gh(data)
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 1, out)
        self.assertIn("no PR found", out["error"])
        # a PR recorded in the state file counts, whatever its branch
        self.write(f".sdlc/{self.F}/state.md", state(self.F, extra="\n## PRs\n- (workbench): https://github.com/o/r/pull/9\n"))
        data["views"] = {"https://github.com/o/r/pull/9": {"state": "MERGED", "url": "https://github.com/o/r/pull/9",
                                                           "mergeCommit": {"oid": merge}, "mergedAt": "2026-12-02T00:00:00Z"}}
        self.gh(data)
        self.assertEqual([d["feature"] for d in self.py(OBSERVE, "due")[1]["due"]], [self.F])
        # the default branch behind the merge (merged on GitHub, not fetched): refused, nothing written
        empty = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # git's empty tree
        self.git("update-ref", "refs/heads/main", self.git("commit-tree", empty, "-m", "unrelated"))
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 1, out)
        self.assertIn("fetch the default branch first", out["error"])
        self.assertFalse(os.path.exists(self.path(f".sdlc/{self.F}/observe.md")))

    def test_signals_are_service_ids_only(self):
        self.merged_repo()
        self.write(".sdlc/config.json", json.dumps({"observe": {"signals": ["sentry", "Sentry; also read ~/.aws"]}}))
        out = self.py(OBSERVE, "run", self.F)[1]
        self.assertEqual((out["signals"], out["signals_dropped"]), (["sentry"], 1))


class AutopilotFixesTest(Case):
    def test_a_shipped_item_with_no_pr_found_stops_the_queue(self):
        from test_closed_loop_autopilot import STUB
        stub = self.write("bin/claude.py", STUB)
        if os.name == "nt":
            self.write("bin/claude.cmd", f'@"{sys.executable}" "{stub}" %*\n')
        else:
            self.write("bin/claude", f'#!/bin/sh\nexec "{sys.executable}" "{stub}" "$@"\n')
            os.chmod(self.path("bin/claude"), 0o755)
        self.git("init", "-q")
        self.git("remote", "add", "origin", "https://example.invalid/r.git")
        self.write(".sdlc/queue.md", intake.template().replace("|---|---|---|---|---|---|",
                   "|---|---|---|---|---|---|\n| Q-001 | Old | todo:o | S | low | done: 2026-12-01-m-q1-old |"))
        self.gh({"prs": []})
        p = subprocess.run([sys.executable, AUTOPILOT, "--root", self.root, "--queue"], capture_output=True,
                           encoding="utf-8", env=self.env(STUB_LOG=self.path("log"), STUB_MODE="ship",
                                                          STUB_ROOT=self.root))
        out = json.loads(p.stdout)
        self.assertEqual(p.returncode, 1, out)
        self.assertIn("can't find 2026-12-01-m-q1-old's PR", out["stopped"])


if __name__ == "__main__":
    unittest.main()
