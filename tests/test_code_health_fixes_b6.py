"""Code-health fixes B6 (CH-13, CH-14, CH-15, CH-19, CH-20, CH-21): one git runner, one config reader, shared
review-findings helpers, and each small copy once."""
import ast
import builtins
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
from unittest import mock

from helpers import PLUGIN_ROOT, ProjectTestCase

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "hooks"))
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))

RUNNER = "hooks/gitq.py"
# Deliberate shims that need subprocess itself, both on GIT_CMD (which holds core.fsmonitor=false): one splits a
# command line too long for the OS (it needs the OSError E2BIG), one reads a diff to a byte cap
SHIMS = {("hooks/gitutil.py", "_run_git_on_review_paths"), ("hooks/gitutil.py", "get_git_diff")}


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


def git_lists(path):
    """Line numbers of list literals that start a git command (`["git", …]` or `[*GIT_CMD, …]`) handed to a call or
    kept in a variable, other than the one definition of a command prefix (`GIT_CMD = [...]`, `BASE = (...)`)."""
    src = read(path)
    tree = ast.parse(src)
    prefixes, commands = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, (ast.List, ast.Tuple)):
            names = {getattr(t, "id", "") for t in node.targets}
            (prefixes if names & {"GIT_CMD", "BASE"} else commands).add(id(node.value))
        if isinstance(node, ast.Call):
            commands.update(id(a) for a in node.args)
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef) and (path, fn.name) in SHIMS:
            prefixes.update(id(n) for n in ast.walk(fn))
    hits = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.List, ast.Tuple)) and node.elts and id(node) in commands - prefixes:
            first = node.elts[0]
            if (isinstance(first, ast.Constant) and first.value == "git" and len(node.elts) > 1) or \
                    (isinstance(first, ast.Starred) and getattr(first.value, "id", "") == "GIT_CMD"):
                hits.append(node.lineno)
    return hits


class CleanupTest(ProjectTestCase):
    def test_git_runs_through_the_runners(self):
        files = [f for pat in ("hooks/*.py", "scripts/*.py", "core/*.py", "hosts/*.py")
                 for f in glob.glob(os.path.join(PLUGIN_ROOT, pat))]
        found = {}
        for path in files:
            rel = os.path.relpath(path, PLUGIN_ROOT).replace(os.sep, "/")
            if rel == RUNNER:
                continue
            hits = git_lists(rel)
            if hits:
                found[rel] = hits
        self.assertEqual(found, {})
        import gitq
        import gitutil
        self.assertIn("core.fsmonitor=false", gitq.BASE)
        self.assertIn("core.fsmonitor=false", gitutil.GIT_CMD)
        # it never raises: a missing folder is a failed run
        code, out, err = gitq.run(self.path("nowhere"), "status")
        self.assertNotEqual(code, 0)

    def test_config_is_read_one_way_and_a_non_object_is_refused(self):
        import sdlc_scopes
        self.assertEqual(sdlc_scopes.repo_config(self.root), ({}, None))
        self.write(".sdlc/config.json", "[1, 2]")
        cfg, why = sdlc_scopes.repo_config(self.root)
        self.assertIsNone(cfg)
        self.assertIn("isn't a JSON object", why)
        self.write(".sdlc/config.json", '{"commands": {"test": "true"}}')
        self.assertEqual(sdlc_scopes.repo_config(self.root)[0]["commands"], {"test": "true"})
        for rel in ("scripts/capabilities.py", "scripts/objects.py", "scripts/ship.py", "scripts/state.py",
                    "scripts/verify.py", "scripts/spec_lock.py"):
            with self.subTest(rel):
                self.assertIsNone(re.search(r"read_repo_(?:json|text)\([^)]*config\.json", read(rel)))
        self.assertEqual(read("hooks/sdlc_scopes.py").count('"show", "HEAD:./.sdlc/config.json"'), 1)
        # verify refuses a config that isn't an object instead of crashing
        self.write(".sdlc/config.json", "[1, 2]")
        self.write(".sdlc/f/state.md", "# f\nStatus: active\nProcess: 3\nCurrent: Stage 2 – Build\n")
        self.write(".sdlc/f/change.md", "# f\n")
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "verify.py"), "--root", self.root,
                            "--feature", "f"], capture_output=True, encoding="utf-8", errors="replace")
        self.assertNotIn("Traceback", p.stdout + p.stderr)
        self.assertIn("isn't a JSON object", p.stdout + p.stderr)

    def test_reviews_record_findings_through_shared_helpers(self):
        src = read("hooks/security_reminder_hook.py")
        self.assertEqual(src.count('"previous_findings_ts", 0'), 1)  # one reader with the TTL
        self.assertGreaterEqual(src.count("_record_findings(session_id"), 2)  # commit and push
        self.assertIn("_merge_findings(state, finding_snapshots)", src)  # Stop
        import security_reminder_hook as hook
        state = {"previous_findings": [{"filePath": "a.py", "category": "XSS", "vulnerableCode": "old",
                                        "diffHash": "h1"}]}
        hook._merge_findings(state, [{"filePath": "a.py", "category": "XSS", "vulnerableCode": "new",
                                      "diffHash": "h2", "turn": 3},
                                     {"filePath": "b.py", "category": "SQLi", "vulnerableCode": "q"}])
        self.assertEqual([f["filePath"] for f in state["previous_findings"]], ["a.py", "b.py"])
        self.assertEqual(state["previous_findings"][0]["diffHash"], "h2")
        self.assertIn("previous_findings_ts", state)

    def test_small_copies_exist_once(self):
        stop, prompt = read("hooks/stop.py"), read("hooks/userpromptsubmit.py")
        for text in (stop, prompt):
            code = [ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
            self.assertLessEqual(len(code), 12)
            self.assertIn("hookify_run", text)
        role = read("hooks/role_guard.py")
        self.assertEqual(role.count('not in " \\t\\n;|&<>()"'), 0)
        self.assertIn("def word_end(", role)
        scopes = read("hooks/sdlc_scopes.py")
        self.assertIn("def _repos_list(", scopes)
        self.assertEqual(scopes.count("read_repo_json(root, WORKBENCH_FILE)"), 1)
        gu = read("hooks/gitutil.py")
        self.assertEqual(gu.count("max(st.st_mtime, st.st_ctime) < cutoff"), 1)
        self.assertEqual(read("hooks/diffstate.py").count("push-sweep reviewed-commit tracking"), 1)
        inv = read("templates/project/ci/invariants.py")
        self.assertIn("def emit(", inv)
        self.assertEqual(inv.count('"fail" if problems else "ok"'), 1)

    def test_ci_script_reads_workbench_once(self):
        self.write("workbench.json", json.dumps({"repos": [{"name": "api", "path": "api"}]}))
        self.write(".sdlc/f/state.md", "# f\nStatus: active\nProcess: 3\n\n## Test lock\n"
                   + "".join(f"- `api/t{i}.py` sha256:{'0' * 64}\n" for i in range(5)))
        self.write(".sdlc/f/change.md", "# f\n\n## Acceptance tests\n\n| AC | Test | Run |\n|---|---|---|\n"
                   + "".join(f"| AC-00{i} | api/t{i}.py › x | `true` |\n" for i in range(1, 6)))
        spec = importlib.util.spec_from_file_location("inv_b6", os.path.join(
            PLUGIN_ROOT, "templates", "project", "ci", "invariants.py"))
        inv = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(inv)
        opened = []
        real_open = builtins.open

        def counting(path, *a, **kw):
            if str(path).endswith("workbench.json"):
                opened.append(path)
            return real_open(path, *a, **kw)
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            with mock.patch.object(builtins, "open", counting):
                try:
                    inv.main([])
                except SystemExit:
                    pass
        finally:
            os.chdir(cwd)
        self.assertLessEqual(len(opened), 1)
