"""Code-health round 2, B2 (CH-2, todo): one baseline reader; doctor never crashes on config's `baseline`; the trust
anchor watches the configured file; CI's growth check and waiver read the baseline at Base: and waive strictly."""
import importlib.util
import json
import os
import subprocess
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook, scaffold

sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import sdlc_scopes  # noqa: E402
import ship  # noqa: E402

SCRIPT = os.path.join(PLUGIN_ROOT, "templates", "project", "ci", "invariants.py")
DOCTOR = os.path.join(PLUGIN_ROOT, "scripts", "doctor.py")
ANCHOR = [sys.executable, os.path.join(HOOKS, "trust_anchor.py")]
STATE = "# login\nStatus: active\nProcess: 3\nTrack: M\nRisk: high\nBase: {base}\nCurrent: Stage 2 – Build\n\n## Deviations\n-\n"
BASELINE = ("# Known failures baseline\n\n## Failing tests\n\n| Package | Test (file › name) | Failure, one line | Since |\n"
            "|---|---|---|---|\n{rows}\n\n## Lint and type errors\n\n| Package | Tool | Rule | File | Count |\n"
            "|---|---|---|---|---|\n| — | none | | | |\n")
ROW_A = "| api | t.py › test_a | boom | abc |"
ROW_B = "| api | t.py › test_b | bang | def |"
LOG = "FAILED t.py::{name} - assert 1 == 2\n=========== 1 failed, 3 passed in 0.12s ===========\n"
COVERAGE = "FAIL Required test coverage of 80% not reached. Total coverage: 52.00%\n"


def invariants():
    spec = importlib.util.spec_from_file_location("ci_invariants", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class BaselineTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "c")
        return self.git("rev-parse", "HEAD")

    def configure(self, value=None, **more):
        cfg = {"docs_dir": "docs/sdlc", **more}
        if value is not None:
            cfg["baseline"] = value
        self.write(".sdlc/config.json", json.dumps(cfg) + "\n")

    def test_one_baseline_reader_and_no_doctor_crash(self):
        inv = invariants()
        here = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, here)
        for value in (None, "", "  ", 5, ["x"], "docs/b.md", "./docs//b.md", "docs\\b.md",
                      os.path.join(os.path.realpath(self.root), "docs", "b.md")):
            with self.subTest(value=value):
                self.configure(value)
                ours = sdlc_scopes.configured_baseline(self.root, {} if value is None else {"baseline": value})
                self.assertEqual(inv.baseline_path(), (ours, None))
        text = BASELINE.format(rows="| — | none | | |\n" + ROW_A + "\n" + ROW_B)
        self.assertEqual(sdlc_scopes.baseline_tests(text), [("api", "t.py › test_a"), ("api", "t.py › test_b")])
        self.assertEqual([k[1:] for k in inv.baseline_rows(text) if k[0] == "test"], sdlc_scopes.baseline_tests(text))
        self.assertIs(ship.configured_baseline, sdlc_scopes.configured_baseline)
        # every reader in the plugin goes through sdlc_scopes: no other copy of the Failing tests section rule
        for rel in ("hooks/trust_anchor.py", "scripts/ship.py", "scripts/scaffold.py", "scripts/doctor.py"):
            with self.subTest(rel), open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
                self.assertNotIn("Failing tests\\s", f.read())
        made = self.path("doctored")
        for args in (["init", "--kind", "brownfield", "--host", "claude-code"], ["step-done", "finalize", "--complete"]):
            self.assertEqual(scaffold(made, *args)[0], 0)
        cfg_path = os.path.join(made, ".sdlc", "config.json")
        for value in (5, "  ", ["x"]):
            with self.subTest(doctor=value):
                with open(cfg_path, encoding="utf-8") as f:
                    cfg = json.load(f)
                cfg["baseline"] = value
                with open(cfg_path, "w", encoding="utf-8") as f:
                    json.dump(cfg, f)
                p = subprocess.run([sys.executable, DOCTOR, "--root", made], capture_output=True, encoding="utf-8",
                                   errors="replace", env={**os.environ, "CLAUDE_PLUGIN_ROOT": PLUGIN_ROOT})
                checks = {c["check"]: c for c in json.loads(p.stdout)["checks"]}  # the report parses: no traceback
                self.assertEqual(checks["baseline"]["status"], "warn")
                self.assertIn("`baseline`", checks["baseline"]["detail"])
        # the generated test job fetches the history when the baseline can waive a run (review r1 M2): the waiver
        # reads the baseline at an active feature's Base:, which a shallow checkout doesn't have. A per-package
        # workflow shows it: the whole-repo one always fetches it, for its invariants step (ADR 0035)
        cfg = {"project": {"kind": "brownfield"},
               "packages": [{"name": "app", "path": ".", "stack": "python", "commands": {"test": "python3 t.py"}}]}
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)

        def checkout_depth():
            code, data, out = scaffold(made, "preview", "builtin:ci:app", json=True)
            self.assertEqual(code, 0, out)
            return "fetch-depth: 0" in data["text"]
        with open(os.path.join(made, ".sdlc", "baseline.md"), "w", encoding="utf-8") as f:
            f.write(BASELINE.format(rows="| — | none | | |"))
        self.assertFalse(checkout_depth())
        with open(os.path.join(made, ".sdlc", "baseline.md"), "w", encoding="utf-8") as f:
            f.write(BASELINE.format(rows=ROW_A))
        self.assertTrue(checkout_depth())

    def test_anchor_watches_the_configured_baseline(self):
        self.write(".gitignore", ".sdlc/.work/\n")
        self.configure("docs/baseline.md")
        self.write("docs/baseline.md", BASELINE.format(rows=ROW_A))
        base = self.commit()[:7]
        self.write(".sdlc/login/state.md", STATE.format(base=base))

        def stop():
            code, out, _, err = run_hook(ANCHOR, {"hook_event_name": "Stop", "cwd": self.root,
                                                  "stop_hook_active": False}, self.root)
            self.assertEqual(code, 0, err)
            return out

        stop()
        self.write("docs/baseline.md", BASELINE.format(rows=ROW_A + "\n" + ROW_B))
        self.assertIn("docs/baseline.md lists failing tests it didn't at Base: api | t.py › test_b",
                      stop()["systemMessage"])
        # a configured path holding a control character is never printed (review r1 L6)
        self.configure("docs/base\x1bline.md")
        self.assertIn("another path", stop()["systemMessage"])
        import trust_anchor  # every notice value is made printable (round-2 review N6)
        self.assertEqual(trust_anchor.printable("t › a\x1b[2J\u202e"), "t › a?[2J?")

    def test_ci_reads_the_baseline_at_base_and_waives_strictly(self):
        def run(*args):
            p = subprocess.run([sys.executable, self.path(".sdlc/ci/invariants.py"), *args, "--json"],
                               cwd=self.root, capture_output=True, encoding="utf-8")
            return p.returncode, [x["code"] for x in json.loads(p.stdout)["problems"]]

        with open(SCRIPT, encoding="utf-8") as f:
            self.write(".sdlc/ci/invariants.py", f.read())
        self.configure()
        self.write(".sdlc/baseline.md", BASELINE.format(rows=ROW_A))
        base = self.commit()
        self.write(".sdlc/state/login.md", STATE.format(base=base[:7]))
        self.write(".sdlc/baseline.md", BASELINE.format(rows=ROW_A + "\n" + ROW_B))
        later = self.commit()  # test_b went in after Base:, with no Deviations line
        self.assertIn("baseline_grew", run("--base", later)[1])  # grown since the feature's Base:
        for name, ok in (("test_a", True), ("test_b", False)):  # test_b wasn't listed at Base:
            with self.subTest(waive=name):
                log = self.write("test.log", LOG.format(name=name))
                self.assertEqual(run("--baseline-tests", log)[0], 0 if ok else 1)
        log = self.write("test.log", LOG.format(name="test_a") + COVERAGE)  # a listed test and a coverage failure
        self.assertEqual(run("--baseline-tests", log)[0], 1)
        # a baseline moved to a new path at the PR is compared with the old file at the base, not taken as new
        self.write(".sdlc/state/login.md", STATE.format(base=later[:7]).replace("Status: active", "Status: done"))
        os.remove(self.path(".sdlc/baseline.md"))
        self.configure("docs/baseline.md")
        self.write("docs/baseline.md", BASELINE.format(rows=ROW_A + "\n" + ROW_B + "\n| api | t.py › test_c | x | y |"))
        self.git("add", "-A")
        self.assertIn("baseline_grew", run("--base", later)[1])
        # a short name matching two listed tests by its leaf waives neither, in CI and in Ship
        self.write("docs/baseline.md", BASELINE.format(rows="| api | a.py › test_x | x | y |\n| api | b.py › test_x | x | y |"))
        self.git("add", "-A")
        log = self.write("test.log", LOG.replace("t.py::", "c.py::").format(name="test_x"))
        self.assertEqual(run("--baseline-tests", log)[0], 1)
        listed = ["a.py › test_x", "b.py › test_x"]
        with open(log, encoding="utf-8") as f:
            last = {"failures": ["test: exit 1"], "test_output": {"test": f.read()}}
        self.assertIsNotNone(ship.baseline_match(last, listed)[0])
        exact = {"failures": ["test: exit 1"], "test_output": {"test": LOG.replace("t.py::", "a.py::").format(name="test_x")}}
        self.assertIsNone(ship.baseline_match(exact, listed)[0])  # its full name still matches one
        # a cell written as Markdown code, as setup wrote it in the 3.18.0 smoke test (G5), names the same test
        ticked = ["`a.py` › `test_x`"]
        self.assertIsNone(ship.baseline_match(exact, ticked)[0])
        self.write("docs/baseline.md", BASELINE.format(rows="| api | `a.py` › `test_x` | x | y |"))
        self.git("add", "-A")
        log = self.write("test.log", LOG.replace("t.py::", "a.py::").format(name="test_x"))
        self.assertEqual(run("--baseline-tests", log)[0], 0)
        cov = {"failures": ["test: exit 1"], "test_output": {"test": exact["test_output"]["test"] + COVERAGE}}
        self.assertIsNotNone(ship.baseline_match(cov, listed)[0])


if __name__ == "__main__":
    unittest.main()
