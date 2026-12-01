"""The separated layout, review round 1: the codebase folder checked as a folder, the manifest's case-insensitive
names, ship's UI-evidence and plugin-file checks, freshness, accept, contract and doctor in the codebase, the trust
anchor, and branch clashes.

Record: .sdlc/2026-12-01-l-separated-workbench/change.md (## Review, round 1: CR-01..CR-13, S-1, S-3)."""
import json
import os
import shutil
import sys

from helpers import HOOKS, PLUGIN_ROOT, git, git_out, run_hook
from test_separated import FEATURE, SeparatedCase

sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))

MARK = "open('ran', 'w').write('x')\n"


class CodebaseFolder(SeparatedCase):
    def test_a_linked_codebase_never_runs_commands(self):
        """S-1 / CR-09: a codebase folder that is a link out of the workbench is never a place commands run."""
        import doctor
        import verify
        self.separated_tree()
        outside = self.outside_dir("sdlc-elsewhere-")
        with open(os.path.join(outside, "check.py"), "w", encoding="utf-8") as f:
            f.write(MARK)
        shutil.rmtree(self.path("myproj"))
        os.symlink(outside, self.path("myproj"))
        git(self.root, "checkout", "-q", "-b", FEATURE)
        self.assertEqual(self.state("new", FEATURE, "--track", "M", "--risk", "low", "--task", "x | AC-001 | a")[0], 0)
        last, _ = verify.full(self.root, FEATURE, 60, whole=True)
        self.assertEqual(last["result"], "fail")
        self.assertTrue(any("not run" in f and "myproj" in f for f in last["failures"]), last["failures"])
        for args in (["run-commands"], ["contract"]):
            code, _, out = self.run_scaffold(*args)
            self.assertNotEqual(code, 0, (args, out))
        self.assertFalse(os.path.exists(os.path.join(outside, "ran")))
        r = doctor.Report()
        doctor.check_workbench(r, self.root)
        self.assertTrue(any(c["status"] == "fail" and "myproj" in c["detail"] for c in r.checks), r.checks)
        self.assertEqual(self.run_scaffold("init", "--kind", "brownfield")[0], 0)
        code, _, out = self.run_scaffold("separated", "myproj")
        self.assertNotEqual(code, 0, out)


class SeparatedCommand(SeparatedCase):
    def test_a_case_variant_of_a_listed_repo_is_refused(self):
        """CR-01: a name that differs only in case from a listed repo never adds a second entry."""
        self.assertEqual(self.run_scaffold("init", "--kind", "brownfield")[0], 0)
        self.write_json("workbench.json", {"repos": [{"name": "MyProj", "url": "u1", "role": "specs"}]})
        before = self.read("workbench.json")
        code, _, out = self.run_scaffold("separated", "myproj", "--url", self.src)
        self.assertNotEqual(code, 0, out)
        self.assertEqual(self.read("workbench.json"), before)
        self.assertNotIn("separated", self.read_json(".sdlc/config.json"))

    def test_a_listed_codebase_is_cloned_when_missing_and_another_url_refused(self):
        """CR-06: a fresh clone of the workbench gets its codebase back; a different --url isn't silently dropped."""
        self.assertEqual(self.run_scaffold("init", "--kind", "brownfield")[0], 0)
        self.write_json("workbench.json", {"repos": [{"name": "myproj", "url": self.src, "role": "app", "write": True}]})
        code, _, out = self.run_scaffold("separated", "myproj", "--url", self.outside_dir())
        self.assertNotEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.path("myproj")))
        code, data, out = self.run_scaffold("separated", "myproj")
        self.assertEqual(code, 0, out)
        self.assertTrue(data["cloned"], data)
        self.assertTrue(os.path.isdir(self.path("myproj/.git")))
        self.assertIn("/myproj/", self.read(".gitignore").splitlines())


class SeparatedShipR1(SeparatedCase):
    def ship(self, *extra):
        import subprocess
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "ship.py"), "--root", self.root,
                            FEATURE, *extra], capture_output=True, encoding="utf-8", errors="replace")
        return p.returncode, p.stdout + p.stderr

    def ready(self, config=None, files="myproj/a.py"):
        import verify
        self.separated_tree(config)
        self.start_feature(files)
        self.write("myproj/a.py", "x = 1\n")
        last, notes = verify.full(self.root, FEATURE, 60, whole=True)
        self.assertEqual(last["result"], "pass", last["failures"] + notes)

    def test_the_ui_evidence_guard_does_not_block_a_backend_change(self):
        """CR-02: the codebase has no config of its own, so the UI check uses the workbench's areas."""
        self.ready({"guards": {"ui_evidence": True}})
        code, out = self.ship("--review", "No review ran: test.")
        self.assertEqual(code, 0, out)

    def test_removing_plugin_files_ships_and_nested_or_work_files_do_not(self):
        """CR-03, S-3: a deletion is a cleanup, not a plugin file; one at any depth, or under .sdlc/.work, is refused."""
        with open(os.path.join(self.src, "stale.txt"), "w", encoding="utf-8") as f:
            f.write("x")
        os.makedirs(os.path.join(self.src, ".claude", "rules"))
        with open(os.path.join(self.src, ".claude", "rules", "sdlc.md"), "w", encoding="utf-8") as f:
            f.write("old\n")
        git(self.src, "add", "-A")
        git(self.src, "commit", "-q", "-m", "old sdlc rule")
        self.ready(files="myproj/a.py myproj/.claude/rules/sdlc.md")
        os.remove(self.path("myproj/.claude/rules/sdlc.md"))
        before = self.state_text()
        for rel in ("apps/web/.sdlc/config.json", "apps/web/.claude/rules/sdlc-x.md"):
            self.write(f"myproj/{rel}", "x\n")
            code, out = self.ship("--review", "No review ran: test.")
            self.assertNotEqual(code, 0, out)
            self.assertIn(rel, out)
            self.assertEqual(self.state_text(), before)
            os.remove(self.path(f"myproj/{rel}"))
        self.write("myproj/.sdlc/.work/x", "x\n")
        git(self.path("myproj"), "add", "-f", ".sdlc/.work/x")
        git(self.path("myproj"), "commit", "-q", "-m", "oops")
        code, out = self.ship("--review", "No review ran: test.")
        self.assertNotEqual(code, 0, out)
        self.assertIn(".sdlc/.work/x", out)
        git(self.path("myproj"), "reset", "-q", "--hard", "HEAD~1")
        os.remove(self.path("myproj/.claude/rules/sdlc.md")) if os.path.exists(self.path("myproj/.claude/rules/sdlc.md")) else None
        code, out = self.ship("--review", "No review ran: test.")
        self.assertEqual(code, 0, out)


class SeparatedFreshness(SeparatedCase):
    def hook(self, event, tool=None, cwd=None, **tool_input):
        payload = {"hook_event_name": event, "cwd": cwd or self.root}
        if tool:
            payload.update(tool_name=tool, tool_input=tool_input, tool_response={})
        code, out, _, err = run_hook([sys.executable, os.path.join(HOOKS, "verify_freshness.py")], payload, self.root)
        self.assertEqual(code, 0, err)
        return out

    def scopes(self):
        with open(self.path(".sdlc/.work/verify-freshness.json"), encoding="utf-8") as f:
            return json.load(f)["scopes"]

    def test_the_branched_codebase_starts_stale_and_its_runs_freshen_it(self):
        """CR-04: the codebase's scopes are looked up by the repo's name; its root test covers its packages; a
        codebase file outside every package is the codebase's, not the workbench's."""
        self.separated_tree({"packages": [{"name": "web", "path": "apps/web", "commands": {"test": "python3 check.py"}}]})
        self.start_feature("myproj/a.py myproj/apps/web/b.py")
        self.write("myproj/apps/web/b.py", "x = 1\n")
        self.assertEqual(self.state("advance", FEATURE, "3")[0], 0)
        self.hook("PostToolUse", "Edit", file_path=self.path("tool.py"))
        self.assertTrue(self.scopes()["web"]["stale"], self.scopes())
        self.hook("PostToolUse", "Bash", command="cd myproj && python3 check.py")
        self.assertFalse(self.scopes()["web"]["stale"], self.scopes())
        self.hook("PostToolUse", "Edit", file_path=self.path("myproj/setup.py"))
        st = self.scopes()
        self.assertTrue(st["web"]["stale"], st)
        self.assertIn("myproj/setup.py", st["web"]["reason"])


class SeparatedRoots(SeparatedCase):
    def test_accept_and_root_steps_run_in_the_codebase(self):
        """CR-05, CR-07: the root's accept.start and a monorepo's root steps run in the codebase folder."""
        import verify
        self.separated_tree({"accept": {"start": "python3 serve.py", "base_url": "http://127.0.0.1:9"},
                             "packages": [{"name": "web", "path": "apps/web", "commands": {"test": "python3 check.py"}}],
                             "commands": {"test": "./run-all"}})
        target, why = verify.accept_target(self.root)
        self.assertIsNone(why)
        self.assertEqual(target[2], self.path("myproj"))
        self.write("myproj/run-all", "#!/bin/sh\n")
        code, data, out = self.run_scaffold("contract")
        self.assertEqual(data["scopes"]["(root)"]["not_found"], {}, out)
        self.assertEqual(data["scopes"]["(root)"]["path"], "myproj")


class SeparatedDoctorR1(SeparatedCase):
    def test_doctor_checks_the_codebase_commands_in_the_workbench(self):
        """CR-08: the commands are the workbench config's: doctor checks them there, never sends you to the codebase."""
        import doctor
        self.separated_tree()
        self.assertEqual(self.run_scaffold("init", "--kind", "brownfield", "--force")[0], 0)
        lock = self.read_json(".sdlc/scaffold.lock.json")
        lock["setup"]["complete"] = True  # doctor checks the commands of a finished setup
        self.write_json(".sdlc/scaffold.lock.json", lock)
        r = doctor.Report()
        doctor.check_repo(r, self.root)
        row = next(c for c in r.checks if c["check"] == "commands")
        self.assertNotIn("each app repo", row["detail"])
        self.assertIn("no install", row["detail"])  # the contract ran: only test is recorded


class SeparatedTrustAnchor(SeparatedCase):
    def test_the_anchor_watches_the_codebase_keys_and_nothing_new_elsewhere(self):
        """CR-10: `separated` and `branch_pattern` decide where verify runs and what ships; a workbench without them
        reads as before."""
        import trust_anchor
        base = {"workbench": True, "commands": {"test": "t"}}
        self.assertEqual(trust_anchor.commands(json.dumps(base)),
                         json.dumps({"commands": {"test": "t"}, "packages": None, "docs_dir": None}, sort_keys=True))
        one = trust_anchor.commands(json.dumps(dict(base, separated="myproj")))
        self.assertNotEqual(one, trust_anchor.commands(json.dumps(dict(base, separated="other"))))
        self.assertNotEqual(one, trust_anchor.commands(json.dumps(dict(base, separated="myproj", workbench=False))))
        self.assertNotEqual(one, trust_anchor.commands(json.dumps(dict(base, separated="myproj", branch_pattern="x/{slug}"))))


class SeparatedBranchClash(SeparatedCase):
    def test_a_slug_clash_with_an_earlier_features_branch_is_refused(self):
        """CR-11: `feat/{slug}` from two features with one slug never adopts the first one's commits."""
        self.separated_tree({"branch_pattern": "feat/{slug}"})
        git(self.path("myproj"), "checkout", "-q", "-b", "feat/month-filter")
        with open(self.path("myproj/old.py"), "w", encoding="utf-8") as f:
            f.write("old\n")
        git(self.path("myproj"), "add", "-A")
        git(self.path("myproj"), "commit", "-q", "-m", "an earlier feature")
        git(self.root, "checkout", "-q", "-b", FEATURE)
        self.assertEqual(self.state("new", FEATURE, "--track", "M", "--risk", "low", "--task", "x | AC-001 | a")[0], 0)
        code, out = self.state("repo", FEATURE, "myproj")
        self.assertNotEqual(code, 0, out)
        self.assertIn("feat/month-filter", out)
        self.assertNotIn("myproj", self.read(f".sdlc/{FEATURE}/state.md").split("## Repos")[-1] if "## Repos" in
                         self.read(f".sdlc/{FEATURE}/state.md") else "")


class SeparatedDocsR1(SeparatedCase):
    def test_setup_reference_covers_greenfield_and_advisory(self):
        """CR-12, CR-13."""
        def read(*parts):
            with open(os.path.join(PLUGIN_ROOT, *parts), encoding="utf-8") as f:
                return f.read()
        ref = read("skills", "setting-up-projects", "references", "separated.md")
        self.assertIn("git -C <codebase> init -b main", ref)
        self.assertLess(ref.index("git -C <codebase> init -b main"), ref.index("$S separated <codebase>"))
        self.assertIn("Advisory", ref)
        self.assertNotIn("`mode` step", ref)
        self.assertIn("Keys the user already set stay theirs.",
                      read("skills", "setting-up-projects", "SKILL.md"))
