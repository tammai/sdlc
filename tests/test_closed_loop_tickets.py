"""Spec 14, the review tickets left after round 3 (`.sdlc/2026-12-12-l-closed-loop/change.md` `## Review`): one
"no CI" row for a repo with no CI (M6), the queue's PR wait on the newest shipped row only (L5), a code-health
dismissal matched by its title too (L6), an `Approve` that counts only for a question that says nothing but the row
(R3-M2), this repo's PR recorded under a repo name still needing its merge commit here (R3-L1), a recorded bare-number
PR listed once (R3-L4), and a recorded PR read in a cloned app repo's folder and the issue events read with
`per_page` (R3-L5)."""
import json
import os
import subprocess
import sys
import unittest

from helpers import PLUGIN_ROOT, ask_user_question

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import intake  # noqa: E402
import test_closed_loop_review_fixes as fixes  # noqa: E402
from test_closed_loop_intake import REPORT  # noqa: E402

state = fixes.state
INTAKE = os.path.join(PLUGIN_ROOT, "scripts", "intake.py")
OBSERVE = os.path.join(PLUGIN_ROOT, "scripts", "observe.py")
AUTOPILOT = os.path.join(PLUGIN_ROOT, "scripts", "autopilot.py")
# fixes.GH, which also logs each call's folder and arguments next to its data file
LOGGED_GH = r'''import json, os, sys
with open(os.path.join(os.path.dirname(os.environ["GH_DATA"]), "gh-calls.log"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"cwd": os.getcwd(), "args": sys.argv[1:]}) + "\n")
''' + fixes.GH


def queue(*rows):
    return intake.template().replace("|---|---|---|---|---|---|", "|---|---|---|---|---|---|\n" + "\n".join(rows))


class Case(fixes.Case):
    F = fixes.ObserveFixesTest.F
    merged_repo = fixes.ObserveFixesTest.merged_repo

    def setUp(self):
        super().setUp()
        self.write("bin/gh.py", LOGGED_GH)

    def calls(self):
        if not os.path.exists(self.path("gh-calls.log")):
            return []
        return [json.loads(ln) for ln in self.read("gh-calls.log").splitlines() if ln.strip()]


class NoCiTest(Case):
    def test_a_repo_with_no_ci_gets_one_no_ci_row(self):
        self.merged_repo(runs={})
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 0, out)
        ci = [c for c in out["checks"] if c["check"].startswith("CI")]
        self.assertEqual([(c["check"], c["result"]) for c in ci], [("CI", "listed")], ci)
        self.assertIn("no CI", ci[0]["evidence"])
        self.assertEqual(out["verdict"], "holds")
        self.assertEqual(out["queued"], [])

    def test_a_repo_with_a_workflow_and_no_run_stays_inconclusive(self):
        self.write(".github/workflows/ci.yml", "on: push\n")
        self.merged_repo(runs={})
        out = self.py(OBSERVE, "run", self.F)[1]
        ci = [(c["check"], c["result"]) for c in out["checks"] if c["check"].startswith("CI")]
        self.assertEqual(ci, [("CI on the merge commit", "inconclusive"), ("CI on main", "inconclusive")])


class QueueWaitTest(Case):
    def test_the_queue_checks_only_the_newest_shipped_rows_pr(self):
        from test_closed_loop_autopilot import STUB
        stub = self.write("bin/claude.py", STUB)
        if os.name == "nt":
            self.write("bin/claude.cmd", f'@"{sys.executable}" "{stub}" %*\n')
        else:
            self.write("bin/claude", f'#!/bin/sh\nexec "{sys.executable}" "{stub}" "$@"\n')
            os.chmod(self.path("bin/claude"), 0o755)
        self.git("init", "-q")
        self.git("remote", "add", "origin", "https://example.invalid/r.git")
        text = queue("| Q-001 | Old | todo:o | S | low | done: 2026-12-01-m-q1-old |",
                     "| Q-002 | Newer | todo:w | S | low | done: 2026-12-05-m-q2-newer |",
                     "| Q-003 | Next | todo:n | S | normal | approved |")
        self.write(".sdlc/queue.md", text)
        row = {r["id"]: r for r in intake.rows(text)}["Q-003"]
        self.write(".sdlc/.work/approvals.json", json.dumps({"Q-003": {"by": "dialog", "at": "x",
                                                                        "row": intake.digest(row)}}))
        merged = {"state": "MERGED", "mergeCommit": None, "mergedAt": "2026-12-06T00:00:00Z"}
        # the old row's PR isn't found any more: only the newest shipped row is the one in flight (D4)
        self.gh({"prs": [dict(merged, headRefName="2026-12-05-m-q2-newer", url="u2"),
                         dict(merged, headRefName="2026-12-12-m-q3-item", url="u3")]})
        p = subprocess.run([sys.executable, AUTOPILOT, "--root", self.root, "--queue"], capture_output=True,
                           encoding="utf-8", env=self.env(STUB_LOG=self.path("log"), STUB_MODE="ship",
                                                          STUB_ROOT=self.root))
        out = json.loads(p.stdout)
        self.assertEqual((p.returncode, out["ran"]), (0, ["Q-003"]), out)
        heads = [c["args"][c["args"].index("--head") + 1] for c in self.calls() if "--head" in c["args"]]
        self.assertNotIn("2026-12-01-m-q1-old", heads)
        self.assertEqual(heads, ["2026-12-05-m-q2-newer", "2026-12-12-m-q3-item"])  # one lookup per loop


class DismissalTitleTest(Case):
    def test_a_dismissal_hides_only_the_finding_it_names(self):
        self.write(".sdlc/.work/code-health/2026-11-29.md", REPORT.replace(
            "| CH-3 |", "| CH-4 | dead code | src/old.py:30-40 | unused helper | noise | delete | S | high | new |\n| CH-3 |"))
        self.write(".sdlc/code-health-ignore.md",
                   "- dead code · src/old.py · Unused  module — kept for plugins (2026-11-29)\n")
        code, out = self.py(INTAKE, "collect")
        self.assertEqual(code, 0, out)
        keys = [c["key"] for c in out["candidates"]]
        self.assertNotIn("CH-2@2026-11-29", keys)  # the dismissed one, its title spelled loosely
        self.assertIn("CH-4@2026-11-29", keys)  # same area and path, another problem


class ApprovalQuestionTest(Case):
    def test_approve_counts_only_for_a_question_that_says_only_the_row(self):
        self.py(INTAKE, "add", "--request", "Fix export", "--source", "gh-1", "--size", "S", "--priority", "low")
        env = {"PYTHONUTF8": "1"}
        for n, question in enumerate(("Approve Q-001: Fix export, and also drop the users table?",
                                      "Fix export first, then approve Q-002 too: approve Q-001?",
                                      "Approve Q-001 (Fix export)? Approving also lets it push to main.")):
            ask_user_question(self.root, "plan_approval.py", [(question, "Approve")], "Approve item",
                              ["Approve", "Leave it"], f"toolu_x{n}", env=env)
            self.assertEqual(self.store(), {}, question)
        for n, question in enumerate(("Approve Q-001: Fix export?", "Approve queue item Q-001 (Fix export)?")):
            ask_user_question(self.root, "plan_approval.py", [(question, "Approve")], "Approve item",
                              ["Approve", "Leave it"], f"toolu_ok{n}", env=env)
            self.assertEqual(self.store()["Q-001"]["by"], "dialog", question)


class RecordedPrTicketsTest(Case):
    URL = "https://github.com/o/r/pull/9"

    def view(self, data, key, url, oid):
        data.setdefault("views", {})[key] = {"state": "MERGED", "url": url, "mergeCommit": {"oid": oid},
                                             "mergedAt": "2026-12-02T00:00:00Z"}

    def test_this_repos_pr_under_a_repo_name_still_needs_its_merge_commit(self):
        self.merged_repo()
        self.git("remote", "add", "origin", "https://github.com/o/r.git")
        data = self.read_json("gh.json")
        data["prs"] = []
        self.view(data, self.URL, self.URL, "f" * 40)  # merged on GitHub, not fetched here
        self.gh(data)
        self.write(f".sdlc/{self.F}/state.md", state(self.F, extra=f"\n## PRs\n- r: {self.URL}\n"))
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 1, out)
        self.assertIn("fetch the default branch first", out["error"])
        # another repo's PR under that name is still read as theirs: no merge commit asked for here
        self.write(f".sdlc/{self.F}/state.md", state(self.F, extra="\n## PRs\n- api: https://github.com/o/api/pull/3\n"))
        data["prs"] = [{"headRefName": self.F, "state": "MERGED", "url": "u1",
                        "mergeCommit": {"oid": self.git("rev-parse", "HEAD")}, "mergedAt": "2026-12-02T00:00:00Z"}]
        self.view(data, "https://github.com/o/api/pull/3", "https://github.com/o/api/pull/3", "e" * 40)
        self.gh(data)
        self.assertEqual(self.py(OBSERVE, "run", self.F)[0], 0)

    def test_a_recorded_bare_number_pr_is_listed_once(self):
        merge = self.merged_repo()
        data = self.read_json("gh.json")
        data["prs"][0]["url"] = self.URL
        self.view(data, "9", "https://github.com/O/R/pull/9", merge)  # gh's spelling of the same PR
        self.gh(data)
        self.write(f".sdlc/{self.F}/state.md", state(self.F, extra="\n## PRs\n- (workbench): 9\n"))
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 0, out)
        line = next(ln for ln in self.read(f".sdlc/{self.F}/observe.md").splitlines() if ln.startswith("PR "))
        self.assertEqual(line.lower().count("/pull/9"), 1, line)

    def test_a_recorded_pr_is_read_in_its_cloned_repo_and_events_by_page(self):
        merge = self.merged_repo(issue={"state": "OPEN", "comments": []})
        os.makedirs(self.path("api"))
        data = self.read_json("gh.json")
        self.view(data, "12", "https://github.com/o/api/pull/12", "e" * 40)
        self.gh(data)
        self.write(f".sdlc/{self.F}/state.md", state(self.F, extra="\n## PRs\n- api: 12\n"))
        code, out = self.py(OBSERVE, "run", self.F)
        self.assertEqual(code, 0, out)
        views = [c for c in self.calls() if c["args"][:2] == ["pr", "view"]]
        self.assertEqual([(os.path.realpath(c["cwd"]), c["args"][-1]) for c in views],
                         [(os.path.realpath(self.path("api")), "12")])
        api = [c["args"] for c in self.calls() if c["args"][:1] == ["api"]]
        self.assertEqual(len(api), 1, api)
        self.assertTrue(api[0][1].startswith("repos/{owner}/{repo}/issues/5/events?"), api)
        self.assertIn("per_page=100", api[0][1])
        self.assertTrue(merge)


if __name__ == "__main__":
    unittest.main()
