"""Spec 14 B4: `autopilot.py --queue` runs approved queue items one at a time (D4) and stops for each reason."""
import json
import os
import subprocess
import sys
import unittest

from helpers import PLUGIN_ROOT, ProjectTestCase

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import intake  # noqa: E402

SCRIPT = os.path.join(PLUGIN_ROOT, "scripts", "autopilot.py")
QUEUE = """# Queue

Last ID: Q-003

| ID | Request | Source | Size | Priority | Status |
|---|---|---|---|---|---|
| Q-001 | Fix export | todo:a | S | normal | approved |
| Q-002 | Add filter | todo:b | M | high | approved |
| Q-003 | Tidy docs | todo:c | S | low | new |
"""
# Stands in for claude: logs its argv, then acts on the queue row the prompt names as STUB_MODE says
STUB = r'''import json, os, re, sys
prompt = sys.argv[sys.argv.index("-p") + 1]
with open(os.environ["STUB_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
qid = re.search(r"Q-(\d+)", prompt)
mode, root = os.environ["STUB_MODE"], os.environ["STUB_ROOT"]
path = os.path.join(root, ".sdlc", "queue.md")
text = open(path, encoding="utf-8").read()
feature = f"2026-12-12-m-q{int(qid.group(1))}-item"
if mode == "ship":
    text = re.sub(rf"(?m)^(\| {qid.group(0)} \|.*\| )approved( \|)$", rf"\g<1>done: {feature}\2", text)
    os.makedirs(os.path.join(root, ".sdlc", feature), exist_ok=True)
    open(os.path.join(root, ".sdlc", feature, "state.md"), "w", encoding="utf-8").write(
        f"# {feature}\nStatus: done\nProcess: 3\nCurrent: Stage 4 – Ship\n")
elif mode == "block":
    text = re.sub(rf"(?m)^(\| {qid.group(0)} \|.*\| )approved( \|)$", r"\1blocked: plan approval\2", text)
open(path, "w", encoding="utf-8").write(text)
'''
GH = r'''import json, os, sys
if sys.argv[1:3] == ["pr", "list"]:
    print(json.dumps([{"state": os.environ.get("PR_STATE", "MERGED"), "url": "https://github.com/o/r/pull/1"}]))
    sys.exit(0)
sys.exit(1)
'''


class QueueAutopilotTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        for name, code in (("claude", STUB), ("gh", GH)):
            stub = self.write(f"bin/{name}.py", code)
            if os.name == "nt":
                self.write(f"bin/{name}.cmd", f'@"{sys.executable}" "{stub}" %*\n')
            else:
                self.write(f"bin/{name}", f'#!/bin/sh\nexec "{sys.executable}" "{stub}" "$@"\n')
                os.chmod(self.path(f"bin/{name}"), 0o755)

    def reset(self, approved=("Q-001", "Q-002")):
        self.write(".sdlc/queue.md", QUEUE)
        rows = {r["id"]: r for r in intake.rows(QUEUE)}  # an approval holds for the row the owner saw (its digest)
        self.write(".sdlc/.work/approvals.json",
                   json.dumps({q: {"by": "dialog", "at": "x", "row": intake.digest(rows[q])} for q in approved}))
        if os.path.exists(self.path("calls.log")):
            os.remove(self.path("calls.log"))

    def autopilot(self, mode, pr="MERGED", *extra):
        env = dict(os.environ, PATH=self.path("bin") + os.pathsep + os.environ["PATH"], STUB_LOG=self.path("calls.log"),
                   STUB_MODE=mode, STUB_ROOT=self.root, PR_STATE=pr)
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root, "--queue", *extra], capture_output=True,
                           encoding="utf-8", env=env)
        calls = [json.loads(ln) for ln in self.read("calls.log").splitlines()] \
            if os.path.exists(self.path("calls.log")) else []
        return p.returncode, json.loads(p.stdout), calls

    def test_runs_items_one_at_a_time_and_stops_for_each_reason(self):
        self.reset()
        code, out, calls = self.autopilot("ship")  # each PR merged: the next item may start
        self.assertEqual([c[1] for c in calls], ["/sdlc:start Q-002 --autopilot", "/sdlc:start Q-001 --autopilot"])
        self.assertEqual(out["ran"], ["Q-002", "Q-001"])
        self.assertIn("no approved row", out["stopped"])
        self.assertEqual(code, 0)
        self.assertFalse(any("--dangerously-skip-permissions" in c for c in calls))

        self.reset()
        code, out, calls = self.autopilot("ship", "OPEN")  # D4: waits for the owner's merge
        self.assertEqual(out["ran"], ["Q-002"])
        self.assertIn("open", out["stopped"])
        self.assertIn("2026-12-12-m-q2-item", out["stopped"])
        self.assertEqual(code, 1)

        self.reset()
        code, out, _ = self.autopilot("block")
        self.assertEqual(out["ran"], ["Q-002"])
        self.assertIn("blocked: plan approval", out["stopped"])

        self.reset()
        code, out, _ = self.autopilot("nothing")
        self.assertEqual(out["ran"], ["Q-002"])
        self.assertIn("unchanged", out["stopped"])

        self.reset(approved=("Q-001",))  # Q-002 is marked approved, but the owner's approval isn't recorded
        code, out, calls = self.autopilot("block")
        self.assertEqual(out["ran"], ["Q-001"])

        self.reset()
        self.write(".sdlc/2026-12-12-m-other/state.md", "# other\nStatus: active\nProcess: 3\nCurrent: Stage 2 – Build\n")
        code, out, calls = self.autopilot("ship")  # one feature in flight already
        self.assertEqual((out["ran"], calls), ([], []))
        self.assertIn("2026-12-12-m-other", out["stopped"])
        os.remove(self.path(".sdlc/2026-12-12-m-other/state.md"))

        self.reset()
        self.write(".sdlc/.work/trust-anchor.json", json.dumps({"x": {"notices": ["config changed"]}}))
        code, out, calls = self.autopilot("ship")
        self.assertEqual((out["ran"], calls), ([], []))
        self.assertIn("trust-anchor notice open", out["stopped"])

        code, out, calls = self.autopilot("ship", "MERGED", "login")  # one mode at a time
        self.assertEqual(code, 2)
        self.assertIn("usage", out["stopped"])


if __name__ == "__main__":
    unittest.main()
