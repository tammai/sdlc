"""Code-health fixes B2 (CH-4, CH-18, CH-5): one backlog row reader that takes bolded IDs, one stage pattern for the
hooks, and the stages numbered 1-4 in flow.md and the specs."""
import glob
import os
import re
import sys

from helpers import PLUGIN_ROOT, ProjectTestCase

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "hooks"))
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import sdlc_layout  # noqa: E402
import state  # noqa: E402

BACKLOG = """# Backlog

| ID | Slice | Deps | Status |
|---|---|---|---|
| **B1** | First | — | todo |
| `B2` | Second | B1 | todo |
"""


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


class StateTest(ProjectTestCase):
    def test_slice_start_takes_a_bolded_row(self):
        text = state.set_backlog_status(BACKLOG, "B1", "in progress")
        self.assertIn("| **B1** | First | — | in progress |", text)
        self.assertEqual(state.backlog_status(text, "B1"), "in progress")
        text = state.set_backlog_status(text, "B2", "done")
        self.assertEqual(state.backlog_status(text, "B2"), "done")
        import backlog
        self.assertEqual([r["status"] for r in backlog.slices(text)], ["in progress", "done"])

    def test_active_at_and_one_stage_pattern(self):
        def feature(name, stage, status="active"):
            self.write(f".sdlc/{name}/state.md", f"# {name}\nStatus: {status}\nProcess: 3\n"
                                                 f"Current: Stage {stage} – X\n")
        feature("a-define", 1)
        feature("b-build", 2)
        feature("c-review", 3)
        feature("d-done", 3, status="done")
        self.assertEqual(sorted(n for n, _ in sdlc_layout.active_at(self.root, 2, 3)), ["b-build", "c-review"])
        self.assertEqual([n for n, _ in sdlc_layout.active_at(self.root, 1)], ["a-define"])
        self.assertEqual(sdlc_layout.stage_of("Current: stage 3 – Review\n"), 3)
        self.assertIsNone(sdlc_layout.stage_of("no stage here"))
        pattern = re.compile(r"Current:\\s\*Stage|Current:\\\\s\*Stage")
        for path in glob.glob(os.path.join(PLUGIN_ROOT, "hooks", "*.py")):
            if os.path.basename(path) == "sdlc_layout.py":
                continue
            with open(path, encoding="utf-8") as f:
                self.assertNotIn(r"Current:\s*Stage", f.read(), path)
        self.assertTrue(pattern.pattern)


class DocsTest(ProjectTestCase):
    def test_stages_are_numbered_one_to_four(self):
        flow = read("skills/orchestrator/references/flow-define.md")  # the state template is in Define's file
        for line in ("- [ ] 2 Build", "- [ ] 3 Review", "- [ ] 4 Ship"):
            self.assertIn(line, flow)
        for old in ("- [ ] 4 Build", "- [ ] 5 Review", "- [ ] 8 Ship"):
            self.assertNotIn(old, flow)
        spec02 = read("docs/specs/02-orchestration.md")
        self.assertIn("1 Define, 2 Build, 3 Review, 4 Ship", spec02)
        self.assertNotIn("4 Build, 5 Review, 8 Ship", spec02)
        spec12 = read("docs/specs/12-control-contract.md")
        self.assertIn("`define` (1), `build` (2), `review` (3), `ship` (4)", spec12)
        self.assertNotIn("Status, Track, Risk, Build, Top model", spec12)
        self.assertNotIn("`risk`, `build`, `top_model`", spec12)
