"""Code-health fixes B9 (CH-6, CH-27, CH-28): the docs say what the code does, the specs' requirement IDs are
unique, and the track matrix's totals are its own grid's."""
import collections
import glob
import os
import re
import unittest

from helpers import PLUGIN_ROOT


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


def matrix_totals(text):
    """({column: always}, {column: conditional}) counted from the step rows, and the two totals rows as written."""
    lines = text.splitlines()
    head = next(i for i, l in enumerate(lines) if l.startswith("| Step | Trivial"))
    cols = [c.strip() for c in lines[head].strip("|").split("|")][1:]
    always, cond, written = collections.Counter(), collections.Counter(), {}
    for line in lines[head + 2:]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells[0].startswith("**Always**") or cells[0].startswith("**Conditional**"):
            written[cells[0].strip("*")] = [int(c.strip("*")) for c in cells[1:]]
            continue
        if cells[0].startswith("**"):
            continue  # a phase heading row
        for col, mark in zip(cols, cells[1:]):
            always[col] += mark == "●"
            cond[col] += mark == "◐"
    return [always[c] for c in cols], [cond[c] for c in cols], written


class DocsTest(unittest.TestCase):
    def test_requirement_ids_are_unique_and_specs_current(self):
        ids = collections.Counter()
        for path in glob.glob(os.path.join(PLUGIN_ROOT, "docs", "specs", "**", "*.md"), recursive=True):
            with open(path, encoding="utf-8") as f:
                ids.update(re.findall(r"^\| ([A-Z]{2,5}-FR-\d{3}) \|", f.read(), re.M))
        self.assertEqual([i for i, n in ids.items() if n > 1], [])
        s02 = read("docs/specs/02-orchestration.md")
        self.assertNotIn("references/start.md", s02)
        self.assertNotIn("Only 2.0 features (`Process: 2`) are anchored", s02)
        self.assertNotIn("picks its own model (ORC-FR-016)", s02)
        s04 = read("docs/specs/04-verification.md")
        self.assertNotIn("In Stage 2 or 5", s04)
        row49 = next(l for l in s04.splitlines() if l.startswith("| VER-FR-049 |"))
        self.assertIn("test_reuse_only_when_both_records_match_the_current_code", row49)
        self.assertNotIn("test_enable_plugin_merges_and_only_removes_its_own_keys", read("docs/specs/01-setup-upgrade-eject.md"))
        self.assertNotIn("implementer-prompt.md", read("docs/specs/06-guardrails-and-conventions.md"))
        self.assertNotIn("a 2.0 feature (`Process: 2`)", read("docs/specs/08-health-and-status.md"))
        s11 = read("docs/specs/11-multi-agent.md")
        self.assertNotIn("all 6 load", s11)
        self.assertNotIn("[inferred]", s11.split("Generated CI (`sdlc-invariants`)", 1)[-1].split("\n", 1)[0])
        self.assertNotIn("spec-questions/<feature>.json", read("docs/specs/rebuild-upgrade/03-sdlc.md"))
        self.assertNotIn("Whether B3 and B4 go ahead is the owner's call", read("docs/specs/13-domain-model.md"))

    def test_track_matrix_totals_and_docs_match(self):
        always, cond, written = matrix_totals(read("docs/track-matrix.md"))
        self.assertEqual(written.get("Always"), always)
        self.assertEqual(written.get("Conditional"), cond)
        svg = read("docs/diagrams/sdlc_track_matrix.svg")
        names = ("Trivial", "S", "M low risk", "M high risk", "L", "L in parts")
        self.assertIn(", ".join(f"{n} {a}" for n, a in zip(names, always)), svg)  # the diagram's description
        self.assertIn("Conditional counts: " + ", ".join(map(str, cond)), svg)
        prd = read("docs/prd.md")
        self.assertIn("[13-domain-model](specs/13-domain-model.md)", prd)
        self.assertNotIn("about 1,000 words", prd)
        runbook = read("docs/runbook.md")
        self.assertNotIn("R1–R19", runbook)
        for cmd in ("conventions", "workbench", "review-rounds", "team", "storybook", "done", "mode", "skip", "checks",
                    "guard", "approval", "add-config-keys"):
            self.assertIn(f"`{cmd}", runbook.split("Every command prints one JSON object", 1)[1], cmd)
        self.assertNotIn("not yet recorded", read("docs/wiki/Limitations.md"))
        self.assertNotIn("state.py sync && state.py advance 2", read("docs/wiki/Everyday-work.md"))
        self.assertIn("Git Bash", read("knowledge/gotchas/windows-bash-is-wsl.md").split("## Fix", 1)[-1])

    def test_model_selection_pointer_resolves(self):
        skill = read("skills/orchestrator/SKILL.md")
        self.assertRegex(skill, r"(?m)^#+ Model selection$")
        self.assertIn("**Models:**", read("skills/orchestrator/references/flow.md"))
