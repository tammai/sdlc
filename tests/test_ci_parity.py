"""The failing-test parser is copied on purpose into the seeded CI script (it imports nothing from the plugin), so
Ship's `--waive-baseline` and CI's `--baseline-tests` must keep reading a runner's output the same way: the tables
are equal and both copies give the same answer on every sample (code health CH-10)."""
import importlib.util
import os
import sys
import unittest

from helpers import PLUGIN_ROOT

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import ship  # noqa: E402
import test_ship  # noqa: E402  (the module, not the class: importing the class would run its tests here too)

spec = importlib.util.spec_from_file_location(
    "seeded_invariants", os.path.join(PLUGIN_ROOT, "templates", "project", "ci", "invariants.py"))
invariants = importlib.util.module_from_spec(spec)
spec.loader.exec_module(invariants)

MORE = [
    "--- FAIL: TestParse (0.00s)\n    --- FAIL: TestParse/empty (0.00s)\nFAIL\nok  other 0.1s\n",
    "FAIL: test_div (tests.test_calc.CalcTest)\n----\nFAILED (failures=1)\n",
    "  ● Console\n  ● calc › adds\nTests:       1 failed, 2 passed, 3 total\n",
    " FAIL  src/calc.test.ts > calc > adds\n Tests  1 failed | 4 passed (5)\n",
    "not ok 1 - adds\n# fail 1\n",
    "✖ failing tests:\n✖ adds (1.2ms)\nℹ fail 1\n",
    "exit 1\n",
    "",
]
NAMES = ["tests/test_calc.py::T::test_mul", "pkg/calc.test.ts > calc > adds", "calc › adds", "TestParse/empty",
         "tests.test_calc.CalcTest.test_div", "plain", "a.b.c", " spaced "]


class CiParityTest(unittest.TestCase):
    def test_the_tables_are_equal(self):
        for table in ("NAMED", "COUNTED"):
            with self.subTest(table):
                self.assertEqual([p.pattern for p in getattr(ship, table)],
                                 [p.pattern for p in getattr(invariants, table)])
                self.assertEqual([p.flags for p in getattr(ship, table)],
                                 [p.flags for p in getattr(invariants, table)])
        self.assertEqual(ship.PYTEST_SUMMARY.pattern, invariants.PYTEST_SUMMARY.pattern)

    def test_both_copies_give_the_same_answers(self):
        outputs = [out for out, _ in test_ship.FailingTestsTest.SAMPLES.values()] + MORE
        for out in outputs:
            with self.subTest(out=out[:40]):
                self.assertEqual(ship.failing_tests(out), invariants.failing_tests(out))
        for name in NAMES:
            with self.subTest(name=name):
                self.assertEqual(ship.leaves(name), invariants.leaves(name))
