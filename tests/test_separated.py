"""The separated layout: a private workbench around one codebase, nothing from sdlc in the codebase (ADR 0034).

Record: .sdlc/2026-12-01-l-separated-workbench/change.md (AC-001 onward)."""
import json
import os
import subprocess
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, git, git_out, run_hook
from helpers import scaffold as run_scaffold_py

sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))

CHECK = "import os, sys; sys.exit(1 if os.path.exists('broken') else 0)\n"
FEATURE = "2026-12-01-m-month-filter"
CHANGE = ("# Month filter\n\n## Acceptance criteria\n\n- **AC-001** Totals are shown per month.\n\n"
          "## Acceptance tests\n\n| AC | Test | Run |\n|---|---|---|\n| AC-001 | manual | checked by hand in the app |\n")


class SeparatedCase(ProjectTestCase):
    """A workbench at self.root (a git repo with one commit) and a codebase to put in it, at self.src."""

    def setUp(self):
        super().setUp()
        git(self.root, "init", "-q", "-b", "main")
        self.write("README.md", "workbench\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "workbench")
        self.src = self.outside_dir("sdlc-codebase-")
        git(self.src, "init", "-q", "-b", "main")
        for rel, text in (("check.py", CHECK), ("README.md", "app\n"), ("apps/web/check.py", CHECK)):
            os.makedirs(os.path.dirname(os.path.join(self.src, rel)), exist_ok=True)
            with open(os.path.join(self.src, rel), "w", encoding="utf-8") as f:
                f.write(text)
        git(self.src, "add", "-A")
        git(self.src, "commit", "-q", "-m", "init")

    def run_scaffold(self, *args):
        code, data, out = run_scaffold_py(self.root, *args, json=True)
        return code, data if isinstance(data, dict) else {}, out

    def write_json(self, rel, data):
        self.write(rel, json.dumps(data))

    def separated_tree(self, config=None):
        """The workbench as `scaffold.py separated` leaves it, written directly (legacy layout, as other tests)."""
        self.write_json(".sdlc/config.json", {"workbench": True, "separated": "myproj",
                                              "commands": {"test": "python3 check.py"}, **(config or {})})
        self.write_json("workbench.json", {"repos": [
            {"name": "myproj", "url": "https://example.com/myproj.git", "role": "app", "write": True}]})
        self.write(".gitignore", "/myproj/\n")
        git(self.root, "clone", "-q", "--", self.src, "myproj")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "separated")

    def state(self, *args):
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "state.py"), "--root", self.root,
                            *args], capture_output=True, encoding="utf-8", errors="replace")
        return p.returncode, p.stdout + p.stderr

    def start_feature(self, files="myproj/a.py"):
        git(self.root, "checkout", "-q", "-b", FEATURE)
        code, out = self.state("new", FEATURE, "--track", "M", "--risk", "low", "--task", f"x | AC-001 | {files}")
        self.assertEqual(code, 0, out)
        self.write(f".sdlc/{FEATURE}/change.md", CHANGE)
        code, out = self.state("repo", FEATURE, "myproj")
        self.assertEqual(code, 0, out)

    def state_text(self):
        return self.read(f".sdlc/{FEATURE}/state.md")


class SeparatedSetup(SeparatedCase):
    def test_separated_records_the_one_codebase_and_refuses_the_rest(self):
        code, _, out = self.run_scaffold("init", "--kind", "brownfield")
        self.assertEqual(code, 0, out)
        before = self.read(".sdlc/config.json")
        # Refused, nothing written: a bad or reserved name, and a pattern that makes no valid branch
        for args in (["..", "--url", self.src], [".sdlc", "--url", self.src], ["docs", "--url", self.src],
                     ["-x", "--url", self.src], ["myproj", "--url", "--upload-pack=x"],
                     ["myproj", "--url", self.src, "--branch-pattern", "feat"],
                     ["myproj", "--url", self.src, "--branch-pattern", "--{slug}"],
                     ["myproj", "--url", self.src, "--branch-pattern", "a..{slug}"],
                     ["myproj", "--url", self.src, "--branch-pattern", "feat/{slug}/"],
                     ["myproj", "--url", self.src, "--branch-pattern", "{nope}"]):
            code, _, out = self.run_scaffold("separated", *args)
            self.assertNotEqual(code, 0, (args, out))
            self.assertEqual(self.read(".sdlc/config.json"), before, args)
            self.assertFalse(os.path.exists(self.path("workbench.json")), args)
            self.assertFalse(os.path.exists(self.path("myproj")), args)
        # Recorded: the workbench, the one writable app, its ignore line, the clone; nothing written in the codebase
        code, data, out = self.run_scaffold("separated", "myproj", "--url", self.src, "--branch-pattern", "feat/{slug}")
        self.assertEqual(code, 0, out)
        config = self.read_json(".sdlc/config.json")
        self.assertIs(config["workbench"], True)
        self.assertEqual(config["separated"], "myproj")
        self.assertEqual(config["branch_pattern"], "feat/{slug}")
        repos = self.read_json("workbench.json")["repos"]
        self.assertEqual([(r["name"], r["role"], r["write"]) for r in repos], [("myproj", "app", True)])
        self.assertIn("/myproj/", self.read(".gitignore").splitlines())
        self.assertTrue(os.path.isdir(self.path("myproj/.git")))
        self.assertEqual(git_out(self.path("myproj"), "status", "--porcelain"), "")
        # Alone, it prints the setting
        code, data, out = self.run_scaffold("separated")
        self.assertEqual(code, 0, out)
        self.assertEqual((data["separated"], data["branch_pattern"]), ("myproj", "feat/{slug}"))
        # Again with the same name: unchanged; a second, different codebase: refused
        self.assertEqual(self.run_scaffold("separated", "myproj", "--url", self.src)[0], 0)
        self.assertEqual(len(self.read_json("workbench.json")["repos"]), 1)
        code, _, out = self.run_scaffold("separated", "other", "--url", self.src)
        self.assertNotEqual(code, 0, out)
        self.assertEqual(self.read_json(".sdlc/config.json")["separated"], "myproj")

    def test_separated_refuses_a_workbench_with_another_writable_repo(self):
        self.assertEqual(self.run_scaffold("init", "--kind", "brownfield")[0], 0)
        self.write_json("workbench.json", {"repos": [{"name": "api", "url": "u1", "role": "app", "write": True}]})
        code, _, out = self.run_scaffold("separated", "myproj", "--url", self.src)
        self.assertNotEqual(code, 0, out)
        self.assertNotIn("separated", self.read_json(".sdlc/config.json"))
        self.assertFalse(os.path.exists(self.path("myproj")))


class SeparatedScopes(SeparatedCase):
    def test_commands_run_in_the_codebase_folder(self):
        import verify
        self.separated_tree()
        code, data, out = self.run_scaffold("commands")
        self.assertEqual(code, 0, out)
        self.assertEqual([(s["cwd"], s["run"]) for s in data["verify"]], [("myproj", "python3 check.py")])
        # A monorepo codebase: each package's folder under the codebase
        config = self.read_json(".sdlc/config.json")
        config["packages"] = [{"name": "web", "path": "apps/web", "commands": {"test": "python3 check.py"}}]
        self.write_json(".sdlc/config.json", config)
        code, data, out = self.run_scaffold("commands")
        self.assertEqual([(s["cwd"], s["scope"]) for s in data["verify"]],
                         [("myproj/apps/web", "web"), ("myproj", "(root)")])  # the root test beside packages too
        code, data, out = self.run_scaffold("contract")
        self.assertEqual(data["scopes"]["web"]["problems"], [], out)  # the folder is found under the codebase
        self.assertEqual(data["scopes"]["web"]["not_found"], {}, out)
        self.assertEqual(data["scopes"]["web"]["path"], "myproj/apps/web")
        del config["packages"]
        self.write_json(".sdlc/config.json", config)
        # verify runs the codebase's commands there, and never asks for the codebase's own config
        self.start_feature()
        self.write("myproj/a.py", "x = 1\n")
        last, notes = verify.full(self.root, FEATURE, 60, whole=True)
        self.assertEqual(last["result"], "pass", last["failures"] + notes)
        self.write("myproj/broken", "")
        self.state("deviation", FEATURE, "myproj/broken What: test. Why: test. Effect: none.")
        last, _ = verify.full(self.root, FEATURE, 60, whole=True)
        self.assertTrue(any("test: exit 1" in f for f in last["failures"]), last["failures"])
        self.assertFalse(any("config" in f for f in last["failures"]), last["failures"])

    def test_anchored_area_globs_cover_the_codebase(self):
        import scaffold
        self.separated_tree()
        code, data, out = self.run_scaffold("config")
        self.assertEqual(code, 0, out)
        areas, defaults = data["config"]["areas"], scaffold.effective_config({})["areas"]
        self.assertIn(".github/**", areas["ci"])
        self.assertIn("myproj/.github/**", areas["ci"])
        self.assertIn("myproj/{infra,infras,deploy,k8s,helm}/**", areas["ci"])
        self.assertEqual(areas["sensitive"], defaults["sensitive"])
        self.assertFalse(any(g.startswith("myproj/**") for a in areas.values() for g in a))


class SeparatedFeature(SeparatedCase):
    def test_codebase_branch_follows_the_pattern(self):
        import sdlc_scopes
        self.separated_tree({"branch_pattern": "feat/{slug}"})
        base = git_out(self.path("myproj"), "rev-parse", "HEAD")
        self.start_feature()
        self.assertEqual(git_out(self.path("myproj"), "branch", "--show-current"), "feat/month-filter")
        self.assertEqual(sdlc_scopes.feature_repos(self.state_text())["myproj"],
                         {"branch": "feat/month-filter", "base": base})
        self.assertEqual(git_out(self.root, "branch", "--show-current"), FEATURE)

    def test_codebase_branch_is_the_feature_name_by_default(self):
        self.separated_tree()
        self.start_feature()
        self.assertEqual(git_out(self.path("myproj"), "branch", "--show-current"), FEATURE)

    def test_a_bad_pattern_in_config_is_refused_never_used(self):
        self.separated_tree({"branch_pattern": "--{slug}"})
        git(self.root, "checkout", "-q", "-b", FEATURE)
        self.assertEqual(self.state("new", FEATURE, "--track", "M", "--risk", "low", "--task", "x | AC-001 | a")[0], 0)
        code, out = self.state("repo", FEATURE, "myproj")
        self.assertNotEqual(code, 0, out)
        self.assertIn("branch_pattern", out)
        self.assertEqual(git_out(self.path("myproj"), "branch", "--show-current"), "main")


class SeparatedShip(SeparatedCase):
    def ship(self, *extra):
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "ship.py"), "--root", self.root,
                            FEATURE, *extra], capture_output=True, encoding="utf-8", errors="replace")
        return p.returncode, p.stdout + p.stderr

    def ready(self):
        import verify
        self.separated_tree({"branch_pattern": "feat/{slug}"})
        self.start_feature()
        self.write("myproj/a.py", "x = 1\n")
        last, notes = verify.full(self.root, FEATURE, 60, whole=True)
        self.assertEqual(last["result"], "pass", last["failures"] + notes)

    def test_codebase_commit_and_pr_say_nothing_of_sdlc(self):
        self.ready()
        code, out = self.ship("--review", "No review ran: test.")
        self.assertEqual(code, 0, out)
        repos = {r["name"]: r for r in json.loads(out)["repos"]}
        mine = repos["myproj"]
        self.assertEqual(mine["branch"], "feat/month-filter")
        with open(mine["message"], encoding="utf-8") as f:
            message = f.read()
        with open(mine["pr_body"], encoding="utf-8") as f:
            body = f.read()
        self.assertEqual(message.strip(), "Month filter")
        self.assertIn("Month filter", body)
        self.assertIn("Totals are shown per month.", body)
        self.assertIn("python3 check.py", body)
        for text in (message, body):
            for word in ("sdlc", "workbench", "Workbench", ".sdlc", "Record", "AC-001", FEATURE):
                self.assertNotIn(word, text)
        git(mine["path"], "commit", "-q", "-F", mine["message"])
        self.assertEqual(git_out(mine["path"], "log", "-1", "--format=%B"), "Month filter")
        # The workbench's own record keeps its wording
        with open(repos["(workbench)"]["pr_body"], encoding="utf-8") as f:
            self.assertIn("workbench", f.read())

    def test_ship_refuses_plugin_files_in_the_codebase(self):
        self.ready()
        before = self.state_text()
        for rel in (".claude/rules/sdlc.md", ".claude/hookify/sdlc-x.md", ".github/workflows/sdlc-verify.yml",
                    ".sdlc/config.json"):
            self.write(f"myproj/{rel}", "x\n")
            code, out = self.ship("--review", "No review ran: test.")
            self.assertNotEqual(code, 0, out)
            self.assertIn(rel, out)
            self.assertEqual(self.state_text(), before)
            self.assertEqual(git_out(self.root, "branch", "--show-current"), FEATURE)
            os.remove(self.path(f"myproj/{rel}"))
        # Committed on the feature branch counts too
        self.write("myproj/.sdlc/baseline.md", "x\n")
        git(self.path("myproj"), "add", "-A")
        git(self.path("myproj"), "commit", "-q", "-m", "oops")
        code, out = self.ship("--review", "No review ran: test.")
        self.assertNotEqual(code, 0, out)
        self.assertIn(".sdlc/baseline.md", out)
        self.assertEqual(self.state_text(), before)


class SeparatedDoctor(SeparatedCase):
    def test_doctor_reports_plugin_files_and_a_bad_codebase_entry(self):
        import doctor
        self.separated_tree()

        def rows():
            r = doctor.Report()
            doctor.check_workbench(r, self.root)
            return r.checks
        self.assertFalse([c for c in rows() if c["status"] == "fail"], rows())
        self.assertFalse(any("myproj" in c["detail"] for c in rows() if c["check"] == "workbench app setup"), rows())
        self.write("myproj/.sdlc/config.json", "{}")
        self.write("myproj/.github/workflows/sdlc-verify.yml", "x")
        failed = [c for c in rows() if c["status"] == "fail"]
        self.assertTrue(any(".sdlc/" in c["detail"] and "sdlc-verify.yml" in c["detail"] for c in failed), failed)
        self.assertFalse(any("myproj" in c["detail"] for c in rows() if c["check"] == "workbench app setup"), rows())
        config = self.read_json(".sdlc/config.json")
        config["separated"] = "nope"
        self.write_json(".sdlc/config.json", config)
        self.assertTrue(any(c["status"] == "fail" and "nope" in c["detail"] for c in rows()), rows())


class SeparatedSession(SeparatedCase):
    def test_session_in_the_codebase_points_to_the_workbench(self):
        self.separated_tree()
        hook = [sys.executable, os.path.join(HOOKS, "session_status.py")]

        def line(cwd):
            code, out, _, err = run_hook(hook, {"hook_event_name": "SessionStart", "cwd": cwd}, cwd)
            self.assertEqual(code, 0, err)
            return (out or {}).get("hookSpecificOutput", {}).get("additionalContext") or ""
        inside = line(self.path("myproj"))
        self.assertIn("start sessions in the workbench", inside)
        self.assertIn(self.root, inside)
        self.assertNotIn("start sessions in the workbench", line(self.root))


class SeparatedDocs(unittest.TestCase):
    def read(self, *parts):
        with open(os.path.join(PLUGIN_ROOT, *parts), encoding="utf-8") as f:
            return f.read()

    def test_setup_asks_and_describes_the_separated_layout(self):
        skill = self.read("skills", "setting-up-projects", "SKILL.md")
        self.assertIn("references/separated.md", skill)
        self.assertIn("integrated or separated", skill)
        self.assertLess(skill.index("integrated or separated"), skill.index("**Mode:**"))
        ref = self.read("skills", "setting-up-projects", "references", "separated.md")
        self.assertIn("$S separated", ref)
        for step in ("ci", "lint", "guardrails", "allowlist", "gitignore"):
            self.assertIn(f"`{step}`", ref)
        self.assertIn("never gets", ref)


if __name__ == "__main__":
    unittest.main()
