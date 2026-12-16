"""Spec 14 B5: `observe.py due` and `run`, after the owner merged: checks in a detached temporary worktree, a verdict,
queue rows for what it found, and the `observed` event. It changes nothing else (D3)."""
import json
import os
import subprocess
import sys
import unittest

from helpers import PLUGIN_ROOT, ProjectTestCase

OBSERVE = os.path.join(PLUGIN_ROOT, "scripts", "observe.py")
STATE_PY = os.path.join(PLUGIN_ROOT, "scripts", "state.py")
GH = r'''import json, os, sys
args = sys.argv[1:]
data = json.load(open(os.environ["GH_DATA"], encoding="utf-8"))
if args[:2] == ["pr", "list"]:
    head = args[args.index("--head") + 1] if "--head" in args else None
    prs = [p for p in data["prs"] if head is None or p["headRefName"] == head]
    print(json.dumps(prs)); sys.exit(0)
if args[:2] == ["run", "list"]:
    sha = args[args.index("--commit") + 1]
    print(json.dumps(data["runs"].get(sha, []))); sys.exit(0)
if args[:2] == ["issue", "view"]:
    print(json.dumps(data["issue"])); sys.exit(0)
for word in ("comment", "reopen", "close", "merge", "edit"):
    if word in args:
        open(os.environ["GH_WRITES"], "a").write(" ".join(args) + "\n")
sys.exit(1)
'''


def state(name, status="done"):
    return f"# {name}\nStatus: {status}\nProcess: 3\nCurrent: Stage 4 – Ship\n\n## Gate log\n-\n\n## Open questions\n-\n"


class ObserveCase(ProjectTestCase):
    def setUp(self):
        super().setUp()
        stub = self.write("bin/gh.py", GH)
        if os.name == "nt":
            self.write("bin/gh.cmd", f'@"{sys.executable}" "{stub}" %*\n')
        else:
            self.write("bin/gh", f'#!/bin/sh\nexec "{sys.executable}" "{stub}" "$@"\n')
            os.chmod(self.path("bin/gh"), 0o755)
        self.gh({"prs": [], "runs": {}, "issue": {}})

    def gh(self, data):
        self.write("gh.json", json.dumps(data))

    def run_py(self, script, *args):
        env = dict(os.environ, PATH=self.path("bin") + os.pathsep + os.environ["PATH"], GH_DATA=self.path("gh.json"),
                   GH_WRITES=self.path("gh-writes.log"))
        p = subprocess.run([sys.executable, script, "--root", self.root, *args], capture_output=True,
                           encoding="utf-8", env=env)
        return p.returncode, json.loads(p.stdout)


class ObserveTest(ObserveCase):
    def test_due_lists_merged_unobserved_features(self):
        os.makedirs(self.path(".sdlc"))
        for name, status in (("2026-12-01-m-merged", "done"), ("2026-12-01-m-open", "done"),
                             ("2026-12-01-m-seen", "done"), ("2026-12-01-m-going", "active")):
            self.write(f".sdlc/{name}/state.md", state(name, status))
        self.write(".sdlc/state/2026-12-01-m-seen.events.jsonl", json.dumps({"type": "observed", "text": "x"}) + "\n")
        self.gh({"prs": [{"headRefName": "2026-12-01-m-merged", "state": "MERGED", "url": "u1",
                          "mergeCommit": {"oid": "a" * 40}, "mergedAt": "2026-12-02T00:00:00Z"},
                         {"headRefName": "2026-12-01-m-open", "state": "OPEN", "url": "u2", "mergeCommit": None},
                         {"headRefName": "2026-12-01-m-seen", "state": "MERGED", "url": "u3",
                          "mergeCommit": {"oid": "b" * 40}, "mergedAt": "2026-12-02T00:00:00Z"},
                         {"headRefName": "2026-12-01-m-going", "state": "MERGED", "url": "u4",
                          "mergeCommit": {"oid": "c" * 40}, "mergedAt": "2026-12-02T00:00:00Z"}],
                 "runs": {}, "issue": {}})
        code, out = self.run_py(OBSERVE, "due")
        self.assertEqual(code, 0, out)
        self.assertEqual([d["feature"] for d in out["due"]], ["2026-12-01-m-merged"])

    def test_run_checks_in_a_detached_worktree_and_queues_findings(self):
        f = "2026-12-01-m-gh-5-export"
        self.git("init", "-q", "-b", "main")
        self.write("flag.txt", "here\n")
        self.write(f".sdlc/{f}/state.md", state(f))
        self.write(f".sdlc/{f}/change.md", "# Export\n\n## Acceptance tests\n\n| AC | Test | Run |\n|---|---|---|\n"
                   "| AC-001 | t › passes | `python3 -c \"print('ok')\"` |\n"
                   "| AC-002 | t › broken | `python3 -c \"import sys; sys.exit(3)\"` |\n"
                   "| AC-003 | t › later | `python3 -c \"import os, sys; sys.exit(0 if os.path.exists('flag.txt') else 1)\"` |\n"
                   "| AC-004 | manual | looked at the page |\n")
        self.write(f".sdlc/{f}/release.md", "# Release\n\nSmoke test: pass\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "merge of export")
        merge = self.git("rev-parse", "HEAD")
        os.remove(self.path("flag.txt"))  # a later merge breaks AC-003
        self.git("commit", "-qam", "later change")
        head = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "-c", "next-item")  # the owner's checkout holds the next item's branch
        self.write("wip.txt", "uncommitted\n")
        self.gh({"prs": [{"headRefName": f, "state": "MERGED", "url": "u1", "mergeCommit": {"oid": merge},
                          "mergedAt": "2026-12-02T00:00:00Z"}],
                 "runs": {merge: [{"name": "ci", "status": "completed", "conclusion": "success"}],
                          head: [{"name": "ci", "status": "completed", "conclusion": "success"}]},
                 "issue": {"state": "CLOSED", "comments": []}})
        code, out = self.run_py(OBSERVE, "run", f)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["verdict"], "regressed")  # AC-002 fails at head and at the merge
        checks = {c["check"]: c for c in out["checks"]}
        self.assertEqual(checks["AC-001"]["result"], "pass")
        self.assertEqual(checks["AC-002"]["result"], "regressed")
        self.assertEqual(checks["AC-003"]["result"], "inconclusive")  # passes at the merge commit
        self.assertEqual(checks["AC-004"]["result"], "listed")  # manual: not run
        self.assertEqual(checks["CI on the merge commit"]["result"], "pass")
        self.assertEqual(checks["release.md smoke test"]["result"], "pass")
        self.assertEqual(checks["issue gh-5"]["result"], "pass")
        report = self.read(f".sdlc/{f}/observe.md")
        self.assertIn("Verdict: regressed", report)
        self.assertIn(f"- observe:{f}#1 ", report)
        queue = self.read(".sdlc/queue.md")
        self.assertIn(f"observe:{f}#1", queue)
        self.assertIn(f"observe:{f}#2", queue)
        self.assertEqual(len([ln for ln in queue.splitlines() if f"observe:{f}#" in ln]), 2)  # AC-002, AC-003
        self.assertTrue(all(ln.endswith("| new |") for ln in queue.splitlines() if "observe:" in ln))
        events = self.read(f".sdlc/state/{f}.events.jsonl")
        self.assertIn('"type": "observed"', events)
        # the owner's checkout untouched; the temporary worktree gone; nothing written to GitHub
        self.assertEqual(self.git("branch", "--show-current"), "next-item")
        self.assertEqual(self.read("wip.txt"), "uncommitted\n")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual(len(self.git("worktree", "list").splitlines()), 1)
        self.assertFalse(os.path.exists(self.path("gh-writes.log")))

    def test_run_without_a_work_folder_and_a_command_missing_here(self):
        """An S feature in the new layout has no `.sdlc/state/<name>/` until something writes there, and a test
        command this machine lacks (exit 127) says nothing about the feature: inconclusive, not regressed."""
        f = "2026-12-03-s-unit-tests"
        self.git("init", "-q", "-b", "main")
        self.write(".sdlc/config.json", json.dumps({"docs_dir": "docs/sdlc"}))
        self.write(f".sdlc/state/{f}.md", state(f))
        self.write(f"docs/sdlc/changes/{f}.md", "# Tests\n\n## Acceptance tests\n\n| AC | Test | Run |\n|---|---|---|\n"
                   "| AC-001 | t › passes | `python3 -c \"print('ok')\"` |\n"
                   "| AC-002 | t › windows | `sdlc-no-such-tool-here test` |\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "merge of tests")
        merge = self.git("rev-parse", "HEAD")
        self.gh({"prs": [{"headRefName": f, "state": "MERGED", "url": "u1", "mergeCommit": {"oid": merge},
                          "mergedAt": "2026-12-03T00:00:00Z"}],
                 "runs": {merge: [{"name": "ci", "status": "completed", "conclusion": "success"}]}, "issue": {}})
        code, out = self.run_py(OBSERVE, "run", f)
        self.assertEqual(code, 0, out)
        checks = {c["check"]: c for c in out["checks"]}
        self.assertEqual(checks["AC-001"]["result"], "pass")
        self.assertEqual(checks["AC-002"]["result"], "inconclusive", checks["AC-002"])
        self.assertIn("can't run here", checks["AC-002"]["evidence"])
        self.assertEqual(out["verdict"], "inconclusive")
        self.assertEqual(out["report"], f".sdlc/state/{f}/observe.md")
        self.assertIn("Verdict: inconclusive", self.read(f".sdlc/state/{f}/observe.md"))

    def test_observed_is_an_event_type_and_keeps_contract_3(self):
        code, out = self.run_py(STATE_PY, "new", "obs", "--track", "M", "--risk", "low", "--footprint", "1",
                                "--task", "Build | AC-001 | a.py")
        self.assertEqual(code, 0, out)
        code, out = self.run_py(STATE_PY, "log", "obs", "observed: holds", "--type", "observed")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["event"]["type"], "observed")
        self.assertEqual(self.read_json(".sdlc/state/obs.json")["contract_version"], 3)


if __name__ == "__main__":
    unittest.main()
