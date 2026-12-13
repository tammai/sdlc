"""Code-health round 2, B3 (todo, SEC-3, SEC-4, CR-4, CR-6): plan approval after a relaxed policy, in advisory mode
and in nested repos; guarded files git ignores; the review's other leftovers."""
import importlib.util
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook, scaffold

sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import capabilities  # noqa: E402
import guarded_changes  # noqa: E402
import sdlc_layout  # noqa: E402
import sdlc_scopes  # noqa: E402
import ship  # noqa: E402

STATE_PY = os.path.join(PLUGIN_ROOT, "scripts", "state.py")
APPROVAL = [sys.executable, os.path.join(HOOKS, "plan_approval.py")]
TASK = ("--risk", "low", "--footprint", "1", "--task", "Build it | AC-001 | a.py")
spec = importlib.util.spec_from_file_location("host_hook_b3", os.path.join(PLUGIN_ROOT, "hosts", "hook.py"))
host_hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host_hook)


class ApprovalTest(ProjectTestCase):
    def py(self, script, root, *args, project=None):
        env = {**os.environ, "PYTHONUTF8": "1"}
        env.pop("CLAUDE_PROJECT_DIR", None)
        if project:
            env["CLAUDE_PROJECT_DIR"] = project
        p = subprocess.run([sys.executable, script, "--root", root, *args], capture_output=True, encoding="utf-8",
                           errors="replace", env=env)
        return p.returncode, p.stdout + p.stderr

    def test_relaxed_policy_advisory_report_and_ignored_work_folder(self):
        self.write_config(approval="always")
        self.assertFalse(os.path.lexists(self.path(".sdlc/.work/.gitignore")))  # the folder exists, unignored
        code, out = self.py(STATE_PY, self.root, "new", "login", "--track", "L", *TASK)
        self.assertEqual(code, 0, out)
        self.assertTrue(sdlc_scopes.write_record(self.root, ".sdlc/.work/asked.json", {}))
        self.assertTrue(os.path.isfile(self.path(".sdlc/.work/.gitignore")))  # a record written there ignores it
        os.remove(self.path(".sdlc/.work/.gitignore"))  # every other writer makes it too (review r1 M4)
        import model_router
        model_router.log(self.root, {"subagent_type": "x", "model": "opus"}, [], None)
        self.assertTrue(os.path.isfile(self.path(".sdlc/.work/.gitignore")))
        import verify_freshness  # the freshness hook too (round-2 review N2)
        os.remove(self.path(".sdlc/.work/.gitignore"))
        verify_freshness.save(self.root, {})
        self.assertTrue(os.path.isfile(self.path(".sdlc/.work/.gitignore")))
        code, out = self.py(STATE_PY, self.root, "set", "login", "Track", "S")  # still covered under always
        self.assertEqual(code, 0, out)
        with open(self.path(sdlc_layout.paths(self.root, "login")["state"]), encoding="utf-8") as f:
            self.assertRegex(f.read(), r"(?m)^Approval floor: S\b")
        self.write_config(approval="ml")  # relaxed, and accepted: S no longer waits
        code, out = self.py(STATE_PY, self.root, "advance", "login", "2", "--gate", "pass")
        self.assertEqual(code, 0, out)
        self.write_config(mode="advisory")
        code, out = scaffold(self.root, "approval", env={"PYTHONUTF8": "1", "CLAUDE_PROJECT_DIR": ""})  # no session
        self.assertEqual(code, 0, out)
        report = json.loads(out)
        self.assertIs(report["enforced"], False)
        self.assertIn("advisory", report["note"])

    def test_nested_repo_features_are_namespaced(self):
        self.write_config(approval="ml")
        os.makedirs(self.path("nested/.git"))
        self.write("nested/.sdlc/config.json", "{}")
        nested = self.path("nested")
        for root in (nested, self.root):  # namesakes in the two repos
            code, out = self.py(STATE_PY, root, "new", "x", "--track", "M", *TASK, project=self.root)
            self.assertEqual(code, 0, out)

        def advance(root):
            return self.py(STATE_PY, root, "advance", "x", "2", "--gate", "pass", project=self.root)[0]

        def prompt(text):
            run_hook(APPROVAL, {"hook_event_name": "UserPromptSubmit", "cwd": self.root, "prompt": text}, self.root,
                     {"PYTHONUTF8": "1", "CLAUDE_PROJECT_DIR": self.root})

        code, out = self.py(STATE_PY, nested, "advance", "x", "2", "--gate", "pass", project=self.root)
        self.assertNotEqual(code, 0, out)
        self.assertIn("nested/x", out)  # the refusal names what to type
        prompt("approve nested/x")  # listed and approved from the outer session
        self.assertEqual(advance(nested), 0)
        self.assertNotEqual(advance(self.root), 0)  # the outer namesake isn't approved by it
        prompt("approve x")  # the session repo's bare name still works
        self.assertEqual(advance(self.root), 0)
        from helpers import ask_user_question  # review r1 L2: a nested key inside a path approves that one only
        for root in (nested, self.root):
            code, out = self.py(STATE_PY, root, "new", "z", "--track", "M", *TASK, project=self.root)
            self.assertEqual(code, 0, out)
        ask_user_question(self.root, "plan_approval.py", [("Approve the plan in nested/z/state.md?", "Approve")],
                          "Approve plan", ["Approve", "Change something"], "toolu_nested")
        z = lambda root: self.py(STATE_PY, root, "advance", "z", "2", "--gate", "pass", project=self.root)[0]  # noqa
        self.assertEqual(z(nested), 0)
        self.assertNotEqual(z(self.root), 0)  # the outer z, also among the path's plain words, isn't approved
        import plan_approval  # review r1 L1, L2: a `..n` folder is nested; a folder link out is never listed
        self.assertEqual(plan_approval.key(self.root, self.path("..n"), "x"), "..n/x")
        self.assertEqual(plan_approval.key(self.root, self.root, "x"), "x")
        outside = self.outside_dir()
        os.makedirs(os.path.join(outside, ".git"))
        os.makedirs(os.path.join(outside, ".sdlc"))
        os.symlink(outside, self.path("ext"))
        self.assertNotIn(self.path("ext"), plan_approval.nested_repos(self.root))
        self.assertIn(nested, plan_approval.nested_repos(self.root))

    def test_ignored_guarded_files_are_seen(self):
        self.git("init", "-q", "-b", "main")
        self.write("a.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        base = self.git("rev-parse", "HEAD")
        self.write(".gitignore", ".eslintrc.json\nnode_modules/\n")  # a new ignore line hides the new config
        self.write(".eslintrc.json", '{"rules": {}}\n')
        self.write("node_modules/x/package.json", '{"dependencies": {"y": "1"}}\n')  # an ignored folder: not walked
        found = [label for _, label in guarded_changes.items(self.root, base, ["lint_config", "dependencies"])]
        self.assertTrue(any(".eslintrc.json" in label for label in found), found)
        self.assertFalse(any("node_modules/x" in label for label in found), found)  # not walked file by file
        # a new .gitignore line hiding a whole folder that holds a manifest (review r1 L4): git lists only `sub/`
        self.write(".gitignore", ".eslintrc.json\nnode_modules/\nsub/\n")
        self.write("sub/package.json", '{"dependencies": {"z": "1"}}\n')
        found = [label for _, label in guarded_changes.items(self.root, base, ["dependencies"])]
        self.assertTrue(any("`sub/`" in label for label in found), found)
        # the item's id carries what the folder holds: a manifest added there later asks again (round-2 review N3)
        ids = {i for i, label in guarded_changes.items(self.root, base, ["dependencies"]) if "`sub/`" in label}
        self.write("sub/inner/requirements.txt", "evil==1\n")
        later = {i for i, label in guarded_changes.items(self.root, base, ["dependencies"]) if "`sub/`" in label}
        self.assertTrue(ids and later and ids != later, (ids, later))
        # round-3 review: a rule matched by git's own line (a leading space is part of it), a folder hidden by
        # .git/info/exclude, and a same-size rewrite with its time reset all count (H1, H2, M1)
        self.write(".gitignore", ".eslintrc.json\nnode_modules/\nsub/\n cfgs/\n")
        self.write(" cfgs/.eslintrc.json", "{}\n")
        found = [label for _, label in guarded_changes.items(self.root, base, ["lint_config"])]
        self.assertTrue(any(" cfgs/" in label for label in found), found)
        self.write(".git/info/exclude", ".npmrc\nex/\n")
        self.write("ex/tsconfig.json", '{"compilerOptions": {"strict": true}}\n')
        before = {i for i, label in guarded_changes.items(self.root, base, ["lint_config"]) if "ex/" in label}
        self.assertTrue(before)
        st = os.stat(self.path("ex/tsconfig.json"))
        self.write("ex/tsconfig.json", '{"compilerOptions": {"strict": false}}')  # one byte shorter: pad it back
        with open(self.path("ex/tsconfig.json"), "a", encoding="utf-8") as f:
            f.write("\n" * (st.st_size - os.path.getsize(self.path("ex/tsconfig.json"))))
        os.utime(self.path("ex/tsconfig.json"), ns=(st.st_atime_ns, st.st_mtime_ns))
        self.assertEqual(os.path.getsize(self.path("ex/tsconfig.json")), st.st_size)
        after = {i for i, label in guarded_changes.items(self.root, base, ["lint_config"]) if "ex/" in label}
        self.assertTrue(after and after != before, (before, after))
        # every creator of .sdlc/.work goes through ensure_work_dir or write_record (round-3 review M2)
        for folder in ("hooks", "scripts"):
            for name in sorted(os.listdir(os.path.join(PLUGIN_ROOT, folder))):
                if name.endswith(".py"):
                    with open(os.path.join(PLUGIN_ROOT, folder, name), encoding="utf-8") as f:
                        src = f.read()
                    with self.subTest(file=name):
                        self.assertNotRegex(src, r"makedirs\([^)\n]*\.work", "a .work folder made directly")
        # a project below the git top level (round-2 review N1): git names its .gitignore from the top
        self.write("proj/.sdlc/config.json", "{}")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "proj")
        inner = self.git("rev-parse", "HEAD")
        self.write("proj/.gitignore", "cfg/\n")
        self.write("proj/cfg/.eslintrc.json", "{}\n")
        found = [label for _, label in guarded_changes.items(self.path("proj"), inner, ["lint_config"])]
        self.assertTrue(any("`cfg/`" in label for label in found), found)
        # an ignored watched file there before the feature isn't its change (review r1 M1): a token-holding .npmrc
        self.write(".npmrc", "//registry/:_authToken=x\n")
        self.write(".git/info/exclude", ".npmrc\n")
        os.utime(self.path(".npmrc"), (1, 1))  # written long before Base
        found = [label for _, label in guarded_changes.items(self.root, base, ["dependencies"])]
        self.assertFalse(any(".npmrc" in label for label in found), found)
        self.assertFalse(any("node_modules/x" in label for label in found), found)

    def test_an_old_file_newly_hidden_without_a_new_line_is_seen(self):
        # round-3 review L3: reordering .gitignore lines or deleting a `!` negation hides an old untracked file with
        # no new line; git's own decision at Base (Base's .gitignore files) tells it from one hidden all along
        self.git("init", "-q", "-b", "main")
        self.write(".gitignore", "*.json\n!.eslintrc.json\n!cfg/\ncfg/\n")
        self.write("a.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        base = self.git("rev-parse", "HEAD")
        if subprocess.run(["git", "-C", self.root, "cat-file", "-e", base]).returncode:
            self.skipTest("Base isn't in this checkout")
        self.write(".eslintrc.json", '{"rules": {}}\n')  # untracked and visible at Base
        self.write("old.json", "{}\n")  # ignored at Base and now: not the feature's change
        self.write("lib/package.json", '{"dependencies": {"y": "1"}}\n')  # visible at Base (the folder isn't hidden)
        for rel in (".eslintrc.json", "old.json", "lib/package.json"):
            os.utime(self.path(rel), (1, 1))  # written long before Base
        guards = ["lint_config", "dependencies"]
        found = [label for _, label in guarded_changes.items(self.root, base, guards)]
        self.assertTrue(any("lint config .eslintrc.json" in label for label in found), found)  # untracked: seen
        self.assertFalse(any("old.json" in label for label in found), found)
        for ignore in ("*.json\n!cfg/\ncfg/\nlib/\n",  # the negation deleted, no line new for it
                       "!.eslintrc.json\n*.json\n!cfg/\ncfg/\nlib/\n"):  # or reordered before the line it undid
            self.write(".gitignore", ignore)
            found = [label for _, label in guarded_changes.items(self.root, base, guards)]
            self.assertTrue(any("lint config .eslintrc.json" in label for label in found), (ignore, found))
            self.assertFalse(any("old.json" in label for label in found), found)
            self.assertTrue(any("`lib/`" in label for label in found), found)  # a new line: seen before this too
        # a folder hidden by reordering, its manifest old: seen through Base's decision too
        self.write(".gitignore", "*.json\n!.eslintrc.json\ncfg/\n!cfg/\nlib/\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "cfg visible")
        base = self.git("rev-parse", "HEAD")
        self.write("cfg/.eslintrc.yml", "rules: {}\n")
        os.utime(self.path("cfg/.eslintrc.yml"), (1, 1))
        os.utime(self.path("cfg"), (1, 1))
        found = [label for _, label in guarded_changes.items(self.root, base, guards)]
        self.assertFalse(any("ignored folder cfg/" in label for label in found), found)
        self.write(".gitignore", "*.json\n!.eslintrc.json\n!cfg/\ncfg/\nlib/\n")
        with open(self.path(".git/index"), "rb") as f:
            index = f.read()
        found = [label for _, label in guarded_changes.items(self.root, base, guards)]
        with open(self.path(".git/index"), "rb") as f:
            self.assertEqual(f.read(), index)  # the user's index is never written
        self.assertTrue(any("ignored folder cfg/" in label for label in found), found)
        # git failing to answer at Base: not checked, never "not hidden"
        real = guarded_changes.git
        with mock.patch.object(guarded_changes, "git", side_effect=lambda root, *a: None if a[:1] == ("ls-tree",)
                               else real(root, *a)):
            with self.assertRaises(guarded_changes.NotChecked):
                guarded_changes.items(self.root, base, guards)

    def test_review_leftovers(self):
        fast = 'import json, sys\nsys.stdin.read()\nprint(json.dumps({"systemMessage": "%s"}))\n'
        self.write("hooks/a.py", fast % "kept")
        self.write("hooks/b.py", "import sys, time\nsys.stdin.read()\ntime.sleep(5)\n")
        payload = {"hook_event_name": "Stop", "cwd": self.root}
        with mock.patch.object(host_hook, "PLUGIN_ROOT", self.root), \
                mock.patch.dict(host_hook.SCRIPTS, {"Stop": ["b.py", "a.py"]}):
            outs, complete = host_hook.run_scripts(payload, None, time.monotonic() + 1.5)
        self.assertFalse(complete)
        self.assertEqual([o.get("systemMessage") for o in outs], ["kept"])  # the finished script keeps its say
        with mock.patch.object(capabilities.gitq, "run", return_value=(-1, "", "")):
            with self.assertRaises(ValueError):
                capabilities.committed(self.root, "docs/spec.md")
        self.write(".sdlc/config.json", "null")
        self.assertTrue(ship.ui_globs(self.root))  # the plugin's areas, no error


if __name__ == "__main__":
    unittest.main()
