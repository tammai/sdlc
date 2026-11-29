"""Code-health round 2, B6 (CH-8, CH-13, CH-14, CH-15): the suite checks host copies once and proves parallel hooks
without a clock; test files take their fixtures from helpers; set-up repos are built once; duplicate tests are
merged."""
import ast
import json
import os

import unittest

import helpers
from helpers import PLUGIN_ROOT, ProjectTestCase

TESTS = os.path.join(PLUGIN_ROOT, "tests")
ME = os.path.basename(__file__)


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


def test_files():
    """Every test module but helpers.py and this file (which names the copies it looks for)."""
    return sorted(f for f in os.listdir(TESTS) if f.endswith(".py") and f not in ("helpers.py", ME))


def function_source(rel, name):
    text = read(rel)
    node = next(n for n in ast.walk(ast.parse(text)) if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(text, node)


def class_names(rel):
    return [n.name for n in ast.walk(ast.parse(read(rel))) if isinstance(n, ast.ClassDef)]


class SuiteTest(unittest.TestCase):
    # AC-016
    def test_ci_and_parallel_test(self):
        ci = read(".github/workflows/ci.yml")
        self.assertNotIn("run: python3 scripts/hosts.py check", ci)  # once, in the suite
        self.assertIn("test_host_copies_exist_and_are_current", ci)  # and the workflow says where
        guard = function_source("tests/test_code_health.py", "test_host_copies_exist_and_are_current")
        self.assertIn('"hosts.py"), "check"', guard)
        self.assertIn("the one", guard)  # its comment says it's the guard
        parallel = function_source("tests/test_code_health_fixes_b7.py", "test_host_hook_runs_scripts_in_parallel")
        b7 = read("tests/test_code_health_fixes_b7.py")
        for clock in ("time.sleep(1)", "assertLess(took", "monotonic() - started"):
            self.assertNotIn(clock, b7)
        self.assertIn("marker", parallel)

    # AC-017
    def test_fixtures_come_from_helpers(self):
        copies = {
            "scaffold.py path": '"scripts", "scaffold.py")',  # each scaffold run goes through helpers.scaffold
            "decision envelope": 'get("hookSpecificOutput", {}).get("permissionDecision")',  # helpers.decision
            "load_tests filter": "def load_tests(",  # helpers.own_tests
            "outside folder": 'mkdtemp(prefix="sdlc-outside-")',  # ProjectTestCase.outside_dir
            "private reader": "    def read(self, rel):",  # ProjectTestCase.read
            "symlink helper": "\ndef link(",  # helpers.link
            "AskUserQuestion payload": '"tool_name": "AskUserQuestion", "tool_use_id": use_id',  # ask_user_question
        }
        for f in test_files():
            text = read(f"tests/{f}")
            for what, needle in copies.items():
                with self.subTest(file=f, copy=what):
                    self.assertNotIn(needle, text)
        for f in ("test_modes.py", "test_objects_setup.py", "test_ci_baseline.py", "test_storybook.py",
                  "test_ui_evidence.py", "test_team_mode.py", "test_project_templates.py", "test_scaffold.py",
                  "test_stack_blueprints.py", "test_guards.py", "test_approval.py", "test_doctor.py"):
            with self.subTest(file=f):
                self.assertRegex(read(f"tests/{f}"), r"\bscaffold\(")
        self.assertIn("ask_user_question(", read("tests/test_trust_anchor.py"))
        for f in ("test_recorded_tests.py", "test_test_lock.py", "test_spec_backed_mode.py", "test_invariants.py"):
            with self.subTest(file=f):
                self.assertIn("load_tests = own_tests(", read(f"tests/{f}"))
        named = [f for f in test_files() if "TestLockTest" in class_names(f"tests/{f}")]
        self.assertEqual(named, ["test_test_lock.py"])  # the invariants stub has its own name
        state_readers = [f for f in test_files() if "def read_state(" in read(f"tests/{f}")]
        self.assertLessEqual(len(state_readers), 1, state_readers)
        # the helpers themselves
        case = ProjectTestCase("run")
        case.setUp()
        self.addCleanup(case.doCleanups)
        root = case.root
        self.assertEqual(helpers.decision("role_guard.py", "Edit", {"file_path": case.path("src/a.ts")}, root,
                                          agent="sdlc:code-reviewer"), "deny")
        self.assertIsNone(helpers.decision("role_guard.py", "Edit", {"file_path": case.path("src/a.ts")}, root))
        code, data, out = helpers.scaffold(root, "init", "--kind", "greenfield", "--host", "claude-code", json=True)
        self.assertEqual(code, 0, out)
        self.assertIsInstance(data, dict)
        self.assertEqual(case.read_json(".sdlc/config.json"), json.loads(case.read(".sdlc/config.json")))
        outside = case.outside_dir()
        self.assertTrue(os.path.isdir(outside))
        self.assertFalse(os.path.realpath(outside).startswith(root + os.sep))

        class A(unittest.TestCase):
            def test_a(self):
                pass

        class B(A):
            def test_b(self):
                pass
        suite = helpers.own_tests(A, B)(unittest.defaultTestLoader, None, None)
        self.assertEqual(sorted(t.id().rsplit(".", 1)[1] for t in suite), ["test_a", "test_b"])

    # AC-018
    def test_built_once_and_merged(self):
        for f in ("test_guardrails_render.py", "test_objects_setup.py", "test_ci_baseline.py", "test_modes.py"):
            with self.subTest(file=f):
                text = read(f"tests/{f}")
                self.assertRegex(text, r"setUpClass|setUpModule")
                self.assertIn("copytree", text)
        for review, first in (("test_objects_review.py", "test_objects"),
                              ("test_objects_setup_review.py", "test_objects_setup"),
                              ("test_guardrails_render_review.py", "test_guardrails_render")):
            with self.subTest(file=review):
                text = read(f"tests/{review}")
                self.assertIn(f"from {first} import", text)
                self.assertNotRegex(text, r"def (sc|run_py|set_up|set_up_repo|config)\(")
                self.assertNotIn("TEMPLATE = ", text)
        wb = read("tests/test_workbench.py")
        self.assertIn("addModuleCleanup", wb)
        self.assertNotIn("cls.addClassCleanup(rmtree, cls._template)", wb)
        for merged in ("test_a_write_true_round_trip_is_reported_until_accepted",
                       "test_a_done_feature_keeps_a_detached_repo_until_its_branch_is_merged"):
            self.assertNotIn(f"def {merged}(", wb)
        watch_off = function_source("tests/test_workbench.py", "test_the_control_files_cannot_turn_the_watch_off")
        self.assertNotIn("for repos in", watch_off)  # its round trip is the dropped-repos test's
        self.assertIn("made writable or removed",
                      function_source("tests/test_workbench.py", "test_an_accept_names_the_dropped_repos_it_clears"))
        stepper = read("plugins/sdlc-stepper/tests/stepper.test.tsx")
        for stub in ("on('turn.step'", "STATE.replace('Stage 2 – Build', 'Stage 3 – Review')",
                     "'python3 \"/p/scripts/ship.py\" ", "const look = async"):
            with self.subTest(stub=stub):
                self.assertLessEqual(stepper.count(stub), 1)
        for name in ("answering", "reviewRepo", "ship", "look"):
            self.assertRegex(stepper, rf"(function|const) {name}\b")
