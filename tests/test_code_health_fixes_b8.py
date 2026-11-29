"""Code-health fixes B8 (CH-22 to CH-26): shared test fixtures, and the repeated tests merged."""
import ast
import glob
import os
import re
import unittest

from helpers import PLUGIN_ROOT

TESTS = os.path.join(PLUGIN_ROOT, "tests")


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


def defs(rel):
    """{function or method name: [class it sits in or None]} for a test file."""
    tree = ast.parse(read(rel))
    out = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            out.setdefault(node.name, []).append(None)
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    out.setdefault(item.name, []).append(node.name)
    return out


class SuiteTest(unittest.TestCase):
    def test_shared_fixtures_live_in_helpers(self):
        helpers = defs("tests/helpers.py")
        for name in ("git", "git_out", "write_config", "ask_user_question", "scaffold"):
            self.assertIn(name, helpers, name)
        for path in glob.glob(os.path.join(TESTS, "test_*.py")):
            rel = os.path.relpath(path, PLUGIN_ROOT).replace(os.sep, "/")
            if rel.startswith("tests/test_code_health_fixes_"):
                continue  # this feature's own red-step files, locked as recorded
            with self.subTest(rel):
                found = defs(rel)
                self.assertNotIn("git", found)
                self.assertNotIn("git_out", found)
        for rel in ("tests/test_approval.py", "tests/test_modes.py", "tests/test_guards.py"):
            with self.subTest(rel):
                self.assertNotIn("config", defs(rel))  # the config-and-accept fixture is helpers.write_config
        for rel in ("tests/test_approval.py", "tests/test_guarded_changes.py", "tests/test_guarded_hardening.py"):
            with self.subTest(rel):
                self.assertNotIn('"tool_name": "AskUserQuestion", "tool_use_id"', read(rel))

    def test_repeated_tests_are_merged(self):
        wb = read("tests/test_workbench.py")
        self.assertNotIn("hidden += [", wb)  # the six deny cases ran twice
        self.assertNotIn("def test_an_other_repos_finding_is_stored_as_its_repo_names_the_file", wb)
        server_class = wb.split("class StopReviewEveryRepo", 1)[1].split("\nclass ", 1)[0]
        for name in ("test_an_other_repo_is_diffed_only_from_what_this_turn_can_vouch_for",
                     "test_names_are_paths_from_the_sessions_cwd",
                     "test_the_other_repos_files_are_ranked_by_their_own_paths",
                     "test_a_repo_touched_early_in_a_long_turn_is_not_trimmed",
                     "test_only_repos_the_review_gate_wants_are_added",
                     "test_a_plain_repo_with_a_nested_repo_adds_nothing"):  # need no fake API server
            self.assertNotIn(f"def {name}", server_class)
        self.assertIsNone(re.search(r"self\.run_in\(shell, root\)\[:2\], \(0, \"ok\"\), self\.run_in\(",
                                    read("tests/test_setup_skill_shell.py")))
        self.assertIn("def setUpClass", read("tests/test_doctor.py"))
        ship = read("tests/test_ship.py")
        self.assertEqual(len(re.findall(r"def test_[a-z_]*control_character", ship)), 1)
        self.assertNotIn("def test_recorded_tests_are_read_only(", read("tests/test_recorded_tests.py"))
        self.assertEqual(read("tests/test_ci_baseline.py").count('invariants.py"), "--baseline-tests"'), 1)  # one runner
        self.assertIn("def re_red_at_base", read("tests/test_test_lock.py"))
        self.assertIn("def assert_returns", read("tests/test_modes.py"))
        self.assertIn("def refused_link", read("tests/test_objects_review.py"))
        self.assertIn("class CiToolchains(ProjectTestCase)", read("tests/test_stack_blueprints.py"))
        for gone in ("tests/test_code_health_plan.py", "tests/test_code_health_review.py"):
            self.assertFalse(os.path.exists(os.path.join(PLUGIN_ROOT, gone)), gone)
        stepper = read("plugins/sdlc-stepper/tests/stepper.test.tsx")
        self.assertIn("function withEngineFallback(", stepper)
        self.assertIn("the band stays empty for", stepper)
