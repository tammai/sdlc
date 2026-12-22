"""The bugs the 2026-12-22 audit reproduced (docs/audits/2026-12-22-limits-and-effort.md), one test each."""
import json
import os
import subprocess
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook

for folder in ("hooks", "scripts"):
    sys.path.insert(0, os.path.join(PLUGIN_ROOT, folder))
import backlog  # noqa: E402
import diff_stats as ds  # noqa: E402
import verify_freshness as vf  # noqa: E402

FRESHNESS = ["python3", os.path.join(HOOKS, "verify_freshness.py")]
STATE = "# Feature: login\nStatus: active\nProcess: 3\nCurrent: Stage 3 – Review\n"


class RepoCase(ProjectTestCase):
    def commit(self):
        """Everything committed; the commit's hash."""
        if not os.path.isdir(os.path.join(self.root, ".git")):
            self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-qm", "x", "--allow-empty")
        return self.git("rev-parse", "HEAD")


class FreshnessTest(RepoCase):
    def result_of(self, command, test="make check", event="PostToolUse"):
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": test}}))
        self.write(".sdlc/login/state.md", STATE)
        self.commit()
        payload = {"hook_event_name": event, "cwd": self.root, "tool_name": "Bash",
                   "tool_input": {"command": command}, "tool_response": {}}
        code, _, _, err = run_hook(FRESHNESS, payload, self.root)
        self.assertEqual(code, 0, err)
        with open(os.path.join(self.root, ".sdlc", ".work", "verify-freshness.json"), encoding="utf-8") as f:
            return [s.get("last_result") for s in json.load(f)["scopes"].values()]

    def test_changed_since_sees_untracked_files_when_the_root_is_a_subfolder(self):
        self.write("app/a.py", "x = 1\n")
        base = self.commit()
        self.write("app/pkg/new.py", "y = 1\n")
        self.assertEqual(vf.changed_since(os.path.join(os.path.realpath(self.root), "app"), base), ["pkg/new.py"])

    def test_changed_since_names_non_ascii_files_as_on_disk(self):
        self.write("pkg/é.py", "x = 1\n")
        base = self.commit()
        self.write("pkg/é.py", "x = 2\n")
        self.write("pkg/ü.py", "y = 1\n")
        self.assertEqual(vf.changed_since(os.path.realpath(self.root), base), ["pkg/é.py", "pkg/ü.py"])

    def test_another_runners_exit_code_is_not_the_configured_tests(self):
        self.write(".sdlc/config.json", "{}")
        # a package's own command, with no root test command beside it
        self.write("api/x.py", "x = 1\n")
        self.write(".sdlc/config.json", json.dumps({"packages": [{"name": "api", "path": "api",
                                                                 "commands": {"test": "make check"}}]}))
        self.write(".sdlc/login/state.md", STATE)
        self.commit()
        for command, want in (("cd api && make check; pytest", "unknown"), ("cd api && make check", "pass")):
            payload = {"hook_event_name": "PostToolUse", "cwd": self.root, "tool_name": "Bash",
                       "tool_input": {"command": command}, "tool_response": {}}
            run_hook(FRESHNESS, payload, self.root)
            with open(os.path.join(self.root, ".sdlc", ".work", "verify-freshness.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["scopes"]["api"].get("last_result"), want, command)

    def test_a_line_after_the_tests_has_its_own_exit_code(self):
        self.assertEqual(self.result_of("make check\necho done"), ["unknown"])
        self.assertEqual(self.result_of("make check\n"), ["pass"])
        self.assertEqual(self.result_of("make check \\\n  VERBOSE=1"), ["pass"])  # one command over two lines
        self.assertIsNone(vf.match_full_run("npm test \\\n  --grep login", ["npm test"]))  # still a filtered run

    def test_a_json_verify_run_counts(self):
        root = os.path.realpath(self.root)
        verify = os.path.join(PLUGIN_ROOT, "scripts", "verify.py")
        for args, runs in (("--json", [("full", None)]), ("--json red AC-001", [("red", "AC-001")]),
                           ("red --json AC-001", [("red", "AC-001")]), ("--help", [])):
            self.assertEqual(vf.verify_runs(f'python3 "{verify}" {args}', root, root, "login")[0], runs, args)


class BacklogTest(unittest.TestCase):
    def test_an_empty_table_does_not_read_the_next_one(self):
        text = ("| ID | Deps | Status |\n|---|---|---|\n\n## Notes\n\n| X | Y | Z |\n|---|---|---|\n"
                "| B9 | B1 | done |\n")
        self.assertEqual(backlog.slices(text), [])


class DiffStatsTest(RepoCase):
    def test_a_js_name_ending_in_a_dollar_finds_its_uses(self):
        self.write("u.js", "export const data$ = 1;\nexport class Base$ {}\n")
        self.write("v.js", "import {data$} from './u.js'; use(data$, 2);\nclass A extends Base$ {}\n")
        self.commit()
        self.assertEqual(ds.count_refs(self.root, "data$", "u.js")[0], 1)
        self.assertEqual(ds.implementations(self.root, "Base$"), 1)

    def test_a_definition_in_a_non_ascii_file_is_not_its_own_caller(self):
        self.write("é.js", "export const zed = 1;\n")
        self.commit()
        self.assertEqual(ds.count_refs(self.root, "zed", "é.js"), (0, 0, 0))

    def test_only_a_new_name_is_a_new_dependency(self):
        self.write("requirements.txt", "flask==1.0\nMy_Pkg\ngit+https://example.invalid/a.git\n")
        self.write("go.mod", "module x\n\ngo 1.22\n\nrequire a.b/old v1.0.0\n")
        base = self.commit()
        self.write("requirements.txt", "flask==2.0\nmy-pkg>=2\nrequests\ngit+https://example.invalid/a.git\n"
                                       "git+https://example.invalid/b.git#egg=bee\n")
        self.write("go.mod", "module x\n\ngo 1.23\n\ntoolchain go1.23.3\n\nrequire (\n\ta.b/old v1.1.0\n"
                             "\ta.b/new v1.0.0 // indirect\n)\n\nrequire a.b/one v1.0.0\nreplace a.b/old => ../old\n"
                             "exclude (\n\ta.b/bad v0.1.0\n)\n")
        found = [d["name"] for d in ds.new_dependencies(self.root, base, ["requirements.txt", "go.mod"])]
        self.assertEqual(found, ["requests", "bee", "a.b/new", "a.b/one"])

    def test_code_after_a_string_opened_mid_line_is_code(self):
        def kinds(*lines):
            scanner = ds.CommentScanner(".py")
            return [scanner.is_comment(line) for line in lines]
        self.assertEqual(kinds('x = """', "text", '"""', "y = 1", "# note"), [False, False, False, False, True])
        self.assertEqual(kinds('"""Doc.', "more", '"""', "y = 1"), [True, True, True, False])
        self.assertEqual(kinds("x = '\"\"\"'", "y = 1  # \"\"\"", "z = 2"), [False, False, False])  # only quoted ones
        self.assertEqual(kinds('x = """a""" + """', "b", '""".strip()', "y = 1"), [False] * 4)

    def test_a_plan_that_is_not_utf_8_is_read(self):
        self.write("a.py", "x = 1\n")
        base = self.commit()
        path = os.path.join(self.root, "plan.md")
        with open(path, "wb") as f:
            f.write(b"\xff\xfe\nBase: " + base.encode() + b"\n## Public Surface\n- export `caf\xe9`\n- export `run`\n")
        self.assertIn("run", ds.plan_surface(path)["export"])
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "diff_stats.py"), "--root", self.root,
                            "--plan", path], capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)


if __name__ == "__main__":
    unittest.main()
