"""Code-health fixes B4 (CH-7, CH-11): CI cancels superseded PR runs, and the suite runs the vendored contract tests."""
import os
import re
import unittest

from helpers import PLUGIN_ROOT


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


class CiTest(unittest.TestCase):
    def test_ci_cancels_superseded_pr_runs(self):
        ci = read(".github/workflows/ci.yml")
        block = re.search(r"^concurrency:\n((?:  .*\n)+)", ci, re.M)
        self.assertIsNotNone(block, "ci.yml has no top-level concurrency group")
        self.assertIn("group: ci-${{ github.workflow }}-${{ github.ref }}", block.group(1))
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", block.group(1))

    def test_vendored_contract_tests_run_in_the_suite(self):
        vendor = read("tests/test_contracts_vendor.py")
        self.assertIn("test_the_vendored_contract_tests_pass", vendor)
        self.assertIn("test_contracts", vendor)
        # the cp1252 check lives once, in the vendored file the suite now runs
        self.assertNotIn("PYTHONIOENCODING", vendor)
        self.assertIn("test_cli_survives_cp1252_console", read("scripts/contracts/v1/test_contracts.py"))
