"""hooks/gitutil.py: the path list the turn's security-review diff is limited to."""
import os
import sys
import unittest

from helpers import HOOKS, ProjectTestCase

sys.path.insert(0, HOOKS)
import gitutil  # noqa: E402


class DiffPathspecTest(ProjectTestCase):
    def test_a_folder_named_dotdot_something_stays_in_the_path_list(self):
        inside = self.path("..hidden/x.py")
        outside = os.path.join(os.path.dirname(self.root), "elsewhere.py")
        self.assertEqual(gitutil._diff_pathspec(self.root, [inside, outside]), ["--", os.path.join("..hidden", "x.py")])
        self.assertEqual(gitutil._diff_pathspec(self.root, [outside]), [])  # only outside: never an unrestricted diff


class SecretShapedTest(unittest.TestCase):
    def test_wrangler_dev_vars_is_never_sent_for_review_like_dot_env(self):
        for path in (".dev.vars", "worker/.dev.vars", "worker\\.dev.vars.staging", "dot_dev.vars", ".env"):
            self.assertTrue(gitutil._is_secret_shaped(path), path)
        for path in ("src/dev.vars.ts", "docs/dev-vars.md"):
            self.assertFalse(gitutil._is_secret_shaped(path), path)


if __name__ == "__main__":
    unittest.main()
