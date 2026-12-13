"""The separated layout, the review's tickets: a package path leading out of the codebase, doctor's plugin-file check
at any depth, and the .gitignore line a failed clone of a listed codebase left behind.

Record: .sdlc/2026-12-01-l-separated-workbench/change.md (## Review, Tickets: S-2, security r2, CR2-04)."""
import os
import subprocess
import sys

from helpers import HOOKS, PLUGIN_ROOT, git
from test_separated import FEATURE, SeparatedCase

sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))

MARK = "open('ran', 'w').write('x')\n"


class PackagePathOutOfCodebase(SeparatedCase):
    def test_a_package_path_with_dotdot_is_refused_and_never_runs(self):
        """S-2: a `packages[].path` that leads out of the separated codebase is refused where scopes are read."""
        import sdlc_scopes
        import verify
        self.separated_tree({"packages": [{"name": "web", "path": "apps/web", "commands": {"test": "python3 check.py"}},
                                          {"name": "evil", "path": "apps/../../evil",
                                           "commands": {"test": "python3 check.py"}}]})
        self.write("evil/check.py", MARK)  # a workbench folder outside the codebase
        cfg = self.read_json(".sdlc/config.json")
        with self.assertRaises(ValueError) as e:
            sdlc_scopes.scopes(cfg)
        self.assertIn("apps/../../evil", str(e.exception))
        self.assertIn("myproj", str(e.exception))
        for bad in ("..", "../x", "a/../../x", "./../x"):
            cfg["packages"][1]["path"] = bad
            with self.assertRaises(ValueError, msg=bad):
                sdlc_scopes.scopes(cfg)
        cfg["packages"][1]["path"] = "a/../b"  # stays inside: fine
        self.assertEqual(sdlc_scopes.scopes(cfg)[1]["path"], "myproj/b")
        subprocess.run(["git", "checkout", "-q", "-b", FEATURE], cwd=self.root, check=True)
        self.assertEqual(self.state("new", FEATURE, "--track", "M", "--risk", "low", "--task", "x | AC-001 | a")[0], 0)
        last, _ = verify.full(self.root, FEATURE, 60, whole=True)
        self.assertEqual(last["result"], "fail")
        self.assertFalse(os.path.exists(self.path("evil/ran")))
        # With no manifest to confirm the codebase, verify still fails without a traceback
        os.remove(self.path("workbench.json"))
        last, _ = verify.full(self.root, FEATURE, 60, whole=True)
        self.assertEqual(last["result"], "fail")
        self.assertFalse(os.path.exists(self.path("evil/ran")))

    def test_doctor_names_it_as_the_commands_failure(self):
        """S-2: doctor reports the path as the commands' failure, without a traceback."""
        import doctor
        self.separated_tree()
        self.assertEqual(self.run_scaffold("init", "--kind", "brownfield", "--force")[0], 0)
        lock = self.read_json(".sdlc/scaffold.lock.json")
        lock["setup"]["complete"] = True
        self.write_json(".sdlc/scaffold.lock.json", lock)
        cfg = self.read_json(".sdlc/config.json")
        cfg["packages"] = [{"name": "evil", "path": "../evil", "commands": {"test": "python3 check.py"}}]
        self.write_json(".sdlc/config.json", cfg)
        r = doctor.Report()
        doctor.check_repo(r, self.root)
        self.assertTrue(any(c["check"] == "commands" and c["status"] == "fail" and "leads out" in c["detail"]
                            for c in r.checks), r.checks)

    def test_an_integrated_package_path_is_left_as_it_was(self):
        """Only the separated layout prefixes its codebase folder, so only there is the path refused."""
        import sdlc_scopes
        cfg = {"packages": [{"name": "x", "path": "../x"}]}
        self.assertEqual(sdlc_scopes.scopes(cfg)[0]["path"], "../x")


class DoctorPluginFilesAtAnyDepth(SeparatedCase):
    def rows(self):
        import doctor
        r = doctor.Report()
        doctor.check_workbench(r, self.root)
        return [c for c in r.checks if c["check"] == "separated codebase"]

    def test_doctor_finds_plugin_files_in_a_package_as_ship_does(self):
        """security r2: doctor's row looks at every depth, with ship's own rule (sdlc_scopes.plugin_owned)."""
        self.separated_tree()
        self.assertEqual([c["status"] for c in self.rows()], ["ok"])
        self.write("myproj/apps/web/.claude/rules/sdlc-x.md", "x")  # untracked
        self.write("myproj/apps/web/.sdlc/config.json", "{}")
        self.write("myproj/apps/web/.sdlc/baseline.md", "x")
        rows = self.rows()
        self.assertEqual([c["status"] for c in rows], ["fail"], rows)
        self.assertIn("apps/web/.claude/rules/sdlc-x.md", rows[0]["detail"])
        self.assertIn("apps/web/.sdlc/", rows[0]["detail"])
        self.assertNotIn("baseline.md", rows[0]["detail"])  # a .sdlc/ folder is one entry, as at the top
        os.remove(self.path("myproj/apps/web/.claude/rules/sdlc-x.md"))
        git(self.path("myproj"), "add", "-A")  # committed counts too
        git(self.path("myproj"), "commit", "-q", "-m", "oops")
        rows = self.rows()
        self.assertEqual([c["status"] for c in rows], ["fail"], rows)
        self.assertIn("apps/web/.sdlc/", rows[0]["detail"])
        # A file sdlc doesn't own, whatever its depth, is fine
        git(self.path("myproj"), "rm", "-rq", "apps/web/.sdlc")
        self.write("myproj/apps/web/.claude/rules/team.md", "x")
        self.assertEqual([c["status"] for c in self.rows()], ["ok"], self.rows())


class FailedCloneOfAListedCodebase(SeparatedCase):
    def test_a_failed_clone_leaves_the_gitignore_as_it_was(self):
        """CR2-04: `separated <listed name>` whose clone fails writes no .gitignore line."""
        self.assertEqual(self.run_scaffold("init", "--kind", "brownfield")[0], 0)
        missing = os.path.join(self.outside_dir(), "nope")
        self.write_json("workbench.json", {"repos": [{"name": "myproj", "url": missing, "role": "app", "write": True}]})
        self.write(".gitignore", "node_modules/\n")
        code, _, out = self.run_scaffold("separated", "myproj")
        self.assertNotEqual(code, 0, out)
        self.assertEqual(self.read(".gitignore"), "node_modules/\n")
        self.assertFalse(os.path.exists(self.path("myproj")))
        # A line that was there already stays
        self.write(".gitignore", "/myproj/\n")
        code, _, out = self.run_scaffold("separated", "myproj")
        self.assertNotEqual(code, 0, out)
        self.assertEqual(self.read(".gitignore"), "/myproj/\n")
