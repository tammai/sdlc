"""scripts/contracts/v1: the vendored shared contracts stay byte-identical to their MANIFEST (spec 01, Distribution)."""
import os
import subprocess
import sys
import unittest

from helpers import PLUGIN_ROOT

VENDORED = os.path.join(PLUGIN_ROOT, "scripts", "contracts", "v1")


class VendoredContractsTest(unittest.TestCase):
    def test_vendored_copy_matches_its_manifest(self):
        p = subprocess.run([sys.executable, os.path.join(VENDORED, "contracts.py"), "vendor-check", VENDORED],
                           capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("matches MANIFEST (contracts 1.", p.stdout)

    def test_the_vendored_contract_tests_pass(self):
        # run_parallel.py discovers tests/ only: the vendored file (its cp1252 console check among them) runs here,
        # from its own folder, as upstream runs it
        p = subprocess.run([sys.executable, "-m", "unittest", "test_contracts"], cwd=VENDORED,
                           capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
