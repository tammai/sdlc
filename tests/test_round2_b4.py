"""Code-health round 2, B4 (CH-3, CH-4, CH-6, CH-10, CH-11): the dead code and imports the report names are gone, and
each small copy it names exists once."""
import ast
import os
import re
import sys
import unittest
from unittest import mock

from helpers import HOOKS, PLUGIN_ROOT

sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import scaffold  # noqa: E402
import spec_lock  # noqa: E402
import verify  # noqa: E402

IMPORTS_CHECKED = ["scripts/brief.py", "scripts/capabilities.py", "scripts/code_health.py", "scripts/context_diet.py",
                   "scripts/diff_stats.py", "scripts/objects.py", "scripts/prune.py", "scripts/spec_lock.py",
                   "scripts/state.py", "scripts/doctor.py", "scripts/ship.py"]


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


def unused_imports(rel):
    """Names a file imports and never uses: top-level imports, and imports inside a function its body never reads."""
    tree = ast.parse(read(rel))
    out = []
    scopes = [tree] + [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for scope in scopes:
        body = scope.body
        imported = {}
        for node in body if scope is tree else ast.walk(scope):
            if isinstance(node, ast.Import):
                for a in node.names:
                    imported[(a.asname or a.name).split(".")[0]] = node
            elif isinstance(node, ast.ImportFrom) and node.module != "__future__":
                for a in node.names:
                    imported[a.asname or a.name] = node
        used = {n.id for n in ast.walk(scope) if isinstance(n, ast.Name)}
        out += [name for name in imported if name not in used]
    return out


class CleanupTest(unittest.TestCase):
    def test_dead_code_and_imports_gone(self):
        for rel in IMPORTS_CHECKED:
            with self.subTest(rel):
                self.assertEqual(unused_imports(rel), [])
        gone = {"hooks/sdlc_review_gate.py": "def _active_feature(", "hooks/globmatch.py": "def judgeable(",
                "scripts/doctor.py": "judgeable", "hooks/llm.py": "_ADAPTIVE_THINKING_MODELS",
                "tests/test_trust_anchor.py": "def slice_in_one_turn("}
        for rel, text in gone.items():
            with self.subTest(rel):
                self.assertNotIn(text, read(rel))
        self.assertIn("filter_by_severity", read("NOTICE.md"))  # kept for upstream parity, and said so

    def test_small_copies_exist_once(self):
        self.assertIs(verify.ac_entries, spec_lock.entries)
        self.assertNotIn("Acceptance criteria\\s", read("scripts/objects.py"))
        self.assertNotIn("def _plugin_version_int", read("hooks/ensure_agent_sdk.py"))
        self.assertEqual(read("hooks/llm.py").count('"CLAUDE_CODE_USE_BEDROCK"'), 1)
        self.assertNotIn("def rule_paths", read("scripts/doctor.py"))
        resolver = 'os.environ.get("CLAUDE_CONFIG_DIR")'
        scripts = [f for f in os.listdir(os.path.join(PLUGIN_ROOT, "scripts")) if f.endswith(".py")]
        self.assertEqual(sum(read(f"scripts/{f}").count(resolver) for f in scripts), 1)
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": "  /x/claude  "}):
            self.assertEqual(scaffold.claude_config_dir(), "/x/claude")  # stripped, as the hooks read it
        ship = read("scripts/ship.py")
        to_stage = re.search(r"^def to_stage\(.*?(?=^def )", ship, re.M | re.S).group(0)
        self.assertIn("changed_since(", to_stage)  # Ship's one changed-file lister
        self.assertNotIn("ls-files", to_stage)
        self.assertNotIn("norm = lambda", ship)
        for rel in ("hooks/plan_approval.py", "hooks/guarded_changes.py", "hooks/trust_anchor.py"):
            with self.subTest(rel):
                self.assertNotIn("open_regular(sdlc_scopes._inside(", read(rel))
        self.assertLessEqual(ship.count("open_regular(sdlc_scopes._inside("), 1)  # the baseline, read as text
        # the scripts that now call the resolver run without --home (3.18.0 smoke test C4: context_diet crashed)
        import subprocess
        import tempfile
        home = tempfile.mkdtemp(prefix="sdlc-config-")
        self.addCleanup(__import__("shutil").rmtree, home, True)
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "context_diet.py"), "--root", home],
                           capture_output=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "CLAUDE_CONFIG_DIR": home})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
