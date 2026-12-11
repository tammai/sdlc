"""scripts/doctor.py: read-only health check of environment, plugin and repo."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import PLUGIN_ROOT, ProjectTestCase, scaffold

DOCTOR = os.path.join(PLUGIN_ROOT, "scripts", "doctor.py")
COMMANDS = {k: "git --version" for k in ("install", "test", "lint", "typecheck", "build")}


class DoctorTest(ProjectTestCase):
    def doctor(self, expect=None, **env):
        p = subprocess.run([sys.executable, DOCTOR, "--root", self.root], capture_output=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "CLAUDE_PLUGIN_ROOT": PLUGIN_ROOT, **env})
        report = json.loads(p.stdout)
        if expect is not None:
            self.assertEqual(p.returncode, expect, p.stdout)
        return {(c["group"], c["check"]): c for c in report["checks"]}, p.returncode

    def sc(self, *args, root=None):
        """scaffold.py's JSON report on the project (or `root`), failing unless it exits 0."""
        code, data, out = scaffold(root or self.root, *args, json=True)
        self.assertEqual(code, 0, out)
        return data

    def check(self, name, group="repo"):
        return self.doctor()[0].get((group, name))

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._set_up = {}  # kind -> a set-up repo, built once for the class (code health CH-22)
        cls.addClassCleanup(lambda: [shutil.rmtree(d, ignore_errors=True) for d in cls._set_up.values()])

    def setup_repo(self, kind="greenfield"):
        # init and finalize write no absolute path (checked), so one set-up repo per kind is copied into each test's
        # project: about 30 scaffold runs fewer per suite
        made = type(self)._set_up.get(kind)
        if made is None:
            made = type(self)._set_up[kind] = tempfile.mkdtemp(prefix="sdlc-doctor-setup-")
            for args in (["init", "--kind", kind, "--host", "claude-code"], ["step-done", "finalize", "--complete"]):
                self.sc(*args, root=made)
        shutil.copytree(made, self.root, symlinks=True, dirs_exist_ok=True)
        self.configure(commands=COMMANDS)
        self.write(".gitignore", ".sdlc/.work/\n.sdlc/state/*.json\n.sdlc/state/*.events.jsonl\n.sdlc/state/*.commands/\n")

    def configure(self, **config):
        path = self.path(".sdlc/config.json")
        with open(path) as f:
            data = json.load(f)
        data.update(config)
        self.write(".sdlc/config.json", json.dumps(data))

    def lock(self, **changes):
        path = self.path(".sdlc/scaffold.lock.json")
        with open(path) as f:
            data = json.load(f)
        data.update(changes)
        self.write(".sdlc/scaffold.lock.json", json.dumps(data))

    def test_environment_and_plugin_checks_always_run(self):
        checks, _ = self.doctor()
        self.assertEqual(checks[("environment", "hook python")]["status"], "ok")  # the launcher the hooks start with
        for key in [("environment", "python"), ("environment", "hook python"), ("environment", "git"),
                    ("environment", "gh"), ("environment", "jq"), ("environment", "security-guidance"),
                    ("plugin", "version"), ("plugin", "hook scripts")]:
            self.assertIn(key, checks)
        self.assertEqual(checks[("plugin", "hook scripts")]["status"], "ok")

    # Windows looks in the running interpreter's folder before PATH, so an empty PATH can't hide a python3.exe there
    @unittest.skipIf(os.path.exists(os.path.join(os.path.dirname(sys.executable), "python3.exe")),
                     "python3.exe sits next to the interpreter; Windows finds it even with an empty PATH")
    def test_hook_python_that_does_not_run_fails(self):
        p = subprocess.run([sys.executable, DOCTOR, "--root", self.root], capture_output=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "CLAUDE_PLUGIN_ROOT": PLUGIN_ROOT, "PATH": ""})
        checks = {(c["group"], c["check"]): c for c in json.loads(p.stdout)["checks"]}
        self.assertEqual(checks[("environment", "hook python")]["status"], "fail")
        self.assertEqual(p.returncode, 1)

    def test_objects_check_and_unused_code_names(self):
        self.setup_repo()
        self.assertIsNone(self.check("objects"))  # switch off: no row
        self.configure(objects=True, docs_dir="docs/sdlc")
        self.write("docs/sdlc/objects.md", "# Objects\n\n## Objects\n\n### Invoice\nA bill.\n- Code: Invoice "
                   "(table invoices)\n\n### Customer\nWho pays.\n- Code: Customer\n- States: `active`\n")
        self.write("src/invoice.py", "class Invoice:\n    pass\n")
        subprocess.run(["git", "init", "-q", self.root], check=True)
        subprocess.run(["git", "-C", self.root, "add", "-A"], check=True)
        row = self.check("objects")
        self.assertEqual(row["status"], "warn", row)
        self.assertIn("Customer", row["detail"])
        self.assertNotIn("Invoice", row["detail"])
        self.write("docs/sdlc/objects.md", "# Objects\n\n`stray`\n")  # a file error fails the row
        self.assertEqual(self.check("objects")["status"], "fail")

    def test_repo_not_set_up_is_a_warning_not_a_failure(self):
        checks, code = self.doctor(expect=0)
        self.assertEqual((checks[("repo", "setup")]["status"], checks[("repo", "setup")]["fix"]),
                         ("warn", "/sdlc:setup"))

    def test_healthy_set_up_repo(self):
        self.setup_repo()
        checks, code = self.doctor(expect=0)
        for name in ("setup", "version", "plugin files", "commands", ".gitignore"):
            self.assertEqual(checks[("repo", name)]["status"], "ok", checks[("repo", name)])

    def test_outside_files_warn(self):
        import shutil
        import tempfile
        self.setup_repo()
        outside = self.outside_dir()
        try:
            os.symlink(outside, self.path("linked"), target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("no symlinks here")
        data = json.load(open(self.path(".sdlc/scaffold.lock.json"), encoding="utf-8"))
        data["files"]["linked/x.md"] = {"class": "seeded", "sha256": "x"}
        self.write(".sdlc/scaffold.lock.json", json.dumps(data))
        found = self.check("plugin files")
        self.assertEqual(found["status"], "warn", found)
        self.assertIn("linked/x.md", found["detail"])

    def test_commands_never_run_warn_until_run_commands(self):
        self.setup_repo()
        self.assertEqual(self.check("commands run")["status"], "warn")
        self.sc("run-commands")
        self.assertIsNone(self.check("commands run"))

    def test_a_monorepos_root_commands_are_checked_and_reported(self):
        # 2026-11-23-s-doctor-root-scope: the root `commands.test` beside packages runs in verify; doctor checks its tool
        # and whether it ran, like a package's
        self.setup_repo()
        os.makedirs(self.path("web"))
        self.configure(packages=[{"name": "web", "path": "web", "commands": COMMANDS}],
                       commands={"test": "nosuch-tool-xyz run"})
        checks, _ = self.doctor()
        self.assertIn("nosuch-tool-xyz", (checks.get(("repo", "command tools")) or {}).get("detail", ""))
        self.configure(commands={"test": "git --version"})
        unrun = self.check("commands run")
        self.assertIsNotNone(unrun)
        self.assertRegex(unrun["detail"], r"(^|, |: )test(,|$)")  # the root's own step, beside web's
        self.sc("run-commands")
        self.assertIsNone(self.check("commands run"))

    def test_an_advisory_repo_names_its_mode_and_needs_no_commands(self):
        # 3.15.0 smoke test D4: advisory records no commands and writes no guardrails, yet doctor failed on both
        self.setup_repo()
        self.configure(mode="advisory", commands={})
        checks, _ = self.doctor()
        self.assertIn("advisory", checks[("repo", "mode")]["detail"])
        self.assertNotEqual(checks[("repo", "commands")]["status"], "fail", checks[("repo", "commands")])
        self.assertNotIn(("repo", "guardrails"), checks)

    def test_old_layout_after_setup_warns_to_upgrade(self):
        self.setup_repo()
        self.assertIsNone(self.check("layout"))
        data = json.load(open(self.path(".sdlc/config.json")))
        del data["docs_dir"]
        self.write(".sdlc/config.json", json.dumps(data))
        found = self.check("layout")
        self.assertEqual(found["status"], "warn")
        self.assertIn("/sdlc:upgrade", found["fix"])

    def test_setup_in_progress(self):
        self.sc("init", "--kind", "greenfield", "--host", "claude-code")
        self.assertIn("in progress", self.check("setup")["detail"])

    def test_missing_commands_fail(self):
        self.setup_repo()
        self.configure(commands={"test": "git --version"})
        c = self.doctor(expect=1)[0][("repo", "commands")]
        self.assertEqual((c["status"], c["detail"]), ("fail", "no install, lint, typecheck, build command"))
        # #76: each check has a stable code, and the failing ones are listed in the shared problem shape
        p = subprocess.run([sys.executable, DOCTOR, "--root", self.root], capture_output=True, encoding="utf-8",
                           env={**os.environ, "CLAUDE_PLUGIN_ROOT": PLUGIN_ROOT})
        problem = next(x for x in json.loads(p.stdout)["problems"] if x["code"] == "repo.commands")
        self.assertEqual((problem["severity"], problem["target"], problem["fix"]), ("error", "commands", c["fix"]))

    def test_command_tools_not_installed_warn(self):
        self.setup_repo()
        self.configure(commands={**COMMANDS, "lint": "nosuchlinter-xyz ."})
        c = self.check("command tools")
        self.assertEqual((c["status"], c["detail"]), ("warn", "not found on PATH: lint needs `nosuchlinter-xyz`"))

    def test_monorepo_commands_per_package(self):
        self.setup_repo()
        os.makedirs(self.path("services/api"))
        self.configure(commands={}, packages=[{"name": "api", "path": "services/api", "commands": COMMANDS},
                                              {"name": "web", "path": "apps/web", "commands": COMMANDS}])
        c = self.check("commands")
        self.assertEqual((c["status"], c["detail"]), ("fail", "web: path 'apps/web' does not exist"))
        os.makedirs(self.path("apps/web"))
        self.assertEqual(self.check("commands")["detail"], "defined for 2 packages")

    def test_version_drift(self):
        self.setup_repo()
        self.lock(scaffold_version="1.0.0")
        self.assertEqual(self.check("version")["fix"], "/sdlc:upgrade")
        self.write(".sdlc/config.json", json.dumps({"min_plugin_version": "99.0.0"}))
        checks, code = self.doctor(expect=1)
        self.assertEqual(checks[("repo", "version")]["status"], "fail")

    def test_corrupt_lock_fails(self):
        self.setup_repo()
        self.write(".sdlc/scaffold.lock.json", "{nope")
        self.assertEqual(self.doctor(expect=1)[0][("repo", "config and lock")]["status"], "fail")

    def test_missing_and_hand_edited_plugin_files(self):
        self.setup_repo()
        self.write(".claude/rules/sdlc.md", "x")
        self.write(".claude/hookify/sdlc-a.md", "y")
        self.sc("record", "generated", ".claude/rules/sdlc.md")
        self.sc("record", "seeded", ".claude/hookify/sdlc-a.md")
        self.write(".claude/rules/sdlc.md", "edited")
        os.remove(self.path(".claude/hookify/sdlc-a.md"))
        c = self.check("plugin files")
        self.assertEqual(c["status"], "warn")
        self.assertIn("missing: .claude/hookify/sdlc-a.md", c["detail"])
        self.assertIn("hand-edited", c["detail"])

    def test_brownfield_without_baseline(self):
        self.setup_repo("brownfield")
        self.assertEqual(self.check("baseline")["status"], "warn")
        self.write(".sdlc/baseline.md", "# baseline\n")
        self.assertEqual(self.check("baseline")["status"], "ok")

    def test_a_conflicting_plugin_still_on_here_warns_until_turned_off(self):
        self.setup_repo()
        config = {"CLAUDE_CONFIG_DIR": self.path("claude-config")}
        self.write("claude-config/settings.json", json.dumps({"enabledPlugins": {"superpowers@mkt": True}}))
        self.assertEqual(self.doctor(**config)[0][("repo", "conflicts")]["status"], "warn")
        self.write(".claude/settings.local.json", json.dumps({"enabledPlugins": {"superpowers@mkt": False}}))
        self.assertNotIn(("repo", "conflicts"), self.doctor(**config)[0])

    def test_sdlc_turned_off_for_the_repo_warns(self):
        # A `false` key leaves the repo with no sdlc hooks at all, and nothing else says so
        self.setup_repo()
        config = {"CLAUDE_CONFIG_DIR": self.path("claude-config")}
        self.write("claude-config/plugins/installed_plugins.json", json.dumps(
            {"version": 2, "plugins": {"sdlc@sdlc": [{"scope": "user", "installPath": PLUGIN_ROOT}]}}))
        self.assertNotIn(("repo", "sdlc plugin"), self.doctor(**config)[0])
        for rel in (".claude/settings.local.json", ".claude/settings.json"):
            self.write(rel, json.dumps({"enabledPlugins": {"sdlc@sdlc": False}}))
            c = self.doctor(**config)[0][("repo", "sdlc plugin")]
            self.assertEqual(c["status"], "warn")
            self.assertIn(rel, c["detail"])
            self.assertIn(rel, c["fix"])
            os.remove(self.path(rel))
        # The local file overrides the committed one
        self.write(".claude/settings.json", json.dumps({"enabledPlugins": {"sdlc@sdlc": False}}))
        self.write(".claude/settings.local.json", json.dumps({"enabledPlugins": {"sdlc@sdlc": True}}))
        self.assertNotIn(("repo", "sdlc plugin"), self.doctor(**config)[0])

    def test_sdlc_off_for_the_repo_is_expected_with_plugin_dir(self):
        # The headless-test recipe turns the installed copy off so only the --plugin-dir checkout loads
        self.setup_repo()
        config = {"CLAUDE_CONFIG_DIR": self.path("claude-config")}
        self.write("claude-config/plugins/installed_plugins.json", json.dumps(
            {"version": 2, "plugins": {"sdlc@sdlc": [{"scope": "user", "installPath": self.path("elsewhere")}]}}))
        self.write(".claude/settings.local.json", json.dumps({"enabledPlugins": {"sdlc@sdlc": False}}))
        c = self.doctor(**config)[0][("repo", "sdlc plugin")]
        self.assertEqual(c["status"], "ok")
        self.assertIn("--plugin-dir", c["detail"])

    def test_a_companion_enabled_here_but_not_installed_warns(self):
        self.setup_repo()
        self.write(".claude/settings.local.json", json.dumps({"enabledPlugins": {"sdlc-extras@sdlc": True}}))
        config = {"CLAUDE_CONFIG_DIR": self.path("claude-config")}
        self.write("claude-config/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {}}))
        self.assertEqual(self.doctor(**config)[0][("repo", "companions")]["status"], "warn")
        self.write("claude-config/plugins/installed_plugins.json", json.dumps(
            {"version": 2, "plugins": {"sdlc-extras@sdlc": [{"scope": "user", "installPath": "x"}]}}))
        self.assertEqual(self.doctor(**config)[0][("repo", "companions")]["status"], "ok")

    def test_a_companion_enabled_for_the_team_counts_too(self):
        self.setup_repo()
        self.write(".claude/settings.json", json.dumps({"enabledPlugins": {"sdlc-extras@sdlc": True}}))
        config = {"CLAUDE_CONFIG_DIR": self.path("claude-config")}
        self.write("claude-config/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {}}))
        self.assertEqual(self.doctor(**config)[0][("repo", "companions")]["status"], "warn")

    def test_set_up_repo_without_a_prd_warns(self):
        self.setup_repo()
        self.assertEqual(self.check("PRD")["status"], "warn")
        self.write("docs/sdlc/prd.md", "# Product\n")  # the default place: <docs>/prd.md
        self.assertEqual(self.check("PRD")["status"], "ok")

    def test_impeccable_mode_without_impeccable_warns(self):
        self.setup_repo()
        self.configure(design="impeccable")
        home = self.path("home")  # impeccable_installed also looks in ~/.agents: keep this machine's out
        config = {"CLAUDE_CONFIG_DIR": self.path("claude-config"), "HOME": home, "USERPROFILE": home}
        check = self.doctor(**config)[0][("repo", "impeccable")]
        self.assertEqual(check["status"], "warn")
        self.assertIn("npx impeccable install", check["fix"])
        self.write("claude-config/plugins/installed_plugins.json", json.dumps(
            {"version": 2, "plugins": {"impeccable@claude-community": [{"scope": "user", "installPath": "/x"}]}}))
        check = self.doctor(**config)[0][("repo", "impeccable")]  # installed, but off for this repo
        self.assertEqual(check["status"], "warn")
        self.assertIn("/sdlc:setup design", check["fix"])
        self.write(".claude/skills/impeccable/SKILL.md", "---\nname: impeccable\n---\n")  # a project install
        self.assertEqual(self.doctor(**config)[0][("repo", "impeccable")]["status"], "ok")
        self.configure(design="builtin")
        self.assertNotIn(("repo", "impeccable"), self.doctor(**config)[0])

    def test_a_refused_impeccable_config_is_named_not_hooks_on(self):
        # security review R2-4 of 2026-11-23-todo-fixes: a linked config.local.json counts as hook off; say why,
        # since /impeccable hooks on writes the file sdlc won't read through the link
        import tempfile
        self.setup_repo()
        self.configure(design="impeccable")
        home = self.path("home")
        config = {"CLAUDE_CONFIG_DIR": self.path("claude-config"), "HOME": home, "USERPROFILE": home}
        self.write(".claude/skills/impeccable/SKILL.md", "---\nname: impeccable\n---\n")
        outside = self.outside_dir()
        with open(os.path.join(outside, "local.json"), "w", encoding="utf-8") as f:
            f.write('{"hook": {"enabled": true}}')
        os.makedirs(self.path(".impeccable"), exist_ok=True)
        try:
            os.symlink(os.path.join(outside, "local.json"), self.path(".impeccable/config.local.json"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        check = self.doctor(**config)[0][("repo", "impeccable")]
        self.assertIn(".impeccable/config.local.json", check["detail"])
        self.assertNotIn("/impeccable hooks on", check["detail"])
        sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
        import scaffold
        self.assertEqual(scaffold.impeccable_config_refused(self.root), [".impeccable/config.local.json"])

    def test_ui_without_design_system_warns(self):
        self.setup_repo()
        self.write("src/App.tsx", "export const App = () => null\n")
        self.assertEqual(self.check("design system")["status"], "warn")
        self.write("docs/sdlc/design-system.md", "# Design system\n")  # setup records docs_dir
        self.assertEqual(self.check("design system")["status"], "ok")

    def test_gitignore(self):
        self.setup_repo()
        self.write(".gitignore", "node_modules/\n")
        self.assertEqual(self.check(".gitignore")["status"], "warn")

    def test_a_linked_gitignore_or_agents_md_is_read_as_absent(self):
        # R2-M2 of 2026-11-22-s-fixed-writers-refuse-links: doctor's .gitignore reads and AGENTS.md warning
        self.setup_repo()
        outside = self.outside_dir()
        with open(os.path.join(outside, "gitignore"), "w", encoding="utf-8") as f:
            f.write(".sdlc/.work/\n.sdlc/state/*.json\n.sdlc/state/*.events.jsonl\n.sdlc/state/*.commands/\n")
        with open(os.path.join(outside, "agents"), "w", encoding="utf-8") as f:
            f.write("<!-- sdlc:begin -->\nsecret\n<!-- sdlc:end -->\n")
        os.remove(self.path(".gitignore"))
        try:
            os.symlink(os.path.join(outside, "gitignore"), self.path(".gitignore"))
            os.symlink(os.path.join(outside, "agents"), self.path("AGENTS.md"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.sc("add-host", "codex")
        c, _ = self.doctor()
        self.assertEqual(c[("repo", ".gitignore")]["status"], "warn")  # the outside lines don't count
        agents = c[("repo", "AGENTS.md")]  # named, never read
        self.assertEqual(agents["status"], "warn")
        self.assertIn("link", agents["detail"])
        self.assertNotIn("secret", json.dumps(agents))

    def test_gitignore_set_up_before_the_control_contract_warns(self):
        # Repos set up on 1.8.1 ignore only .sdlc/.work/; state.py's contract files would get committed
        self.setup_repo()
        self.write(".gitignore", ".sdlc/.work/\n")
        c = self.check(".gitignore")
        self.assertEqual(c["status"], "warn")
        self.assertIn("/sdlc:upgrade", c["fix"])

    def git_init(self):
        subprocess.run(["git", "init", "-q", self.root], check=True, capture_output=True)

    def test_gitignore_other_spellings_git_ignores_are_ok(self):
        # git decides what's ignored, so any spelling it honours passes (bug: only the literal tokens did)
        self.setup_repo()
        self.git_init()
        for text in (".sdlc/.work\n.sdlc/state/\n",
                     "/.sdlc/.work/\n/.sdlc/state/*.json\n/.sdlc/state/*.events.jsonl\n/.sdlc/state/*.commands\n"):
            self.write(".gitignore", text)
            c = self.check(".gitignore")
            self.assertEqual(c["status"], "ok", (text, c))

    def test_gitignore_in_a_git_repo_not_ignoring_warns(self):
        self.setup_repo()
        self.git_init()
        self.write(".gitignore", "node_modules/\n")
        c = self.check(".gitignore")
        self.assertEqual((c["status"], c["fix"]), ("warn", "add `.sdlc/.work/` to .gitignore"))
        self.write(".gitignore", ".sdlc/.work\n")
        c = self.check(".gitignore")
        self.assertEqual(c["status"], "warn")
        self.assertIn(".sdlc/state/*.json", c["detail"])

    def test_gitignore_without_git_accepts_a_spelling_without_slashes(self):
        self.setup_repo()  # not a git repo: doctor reads .gitignore's lines itself
        self.write(".gitignore", "/.sdlc/.work\n.sdlc/state/*.json\n.sdlc/state/*.events.jsonl\n.sdlc/state/*.commands\n")
        self.assertEqual(self.check(".gitignore")["status"], "ok")

    def test_rules_whose_paths_match_nothing(self):
        self.write("src/api/a.ts", "")
        self.write(".claude/rules/api.md", '---\npaths:\n  - "src/api/**/*.{ts,js}"\n---\n# API\n')
        self.write(".claude/rules/db.md", '---\npaths:\n  - "db/migrate/**"\n---\n# DB\n')
        self.write(".claude/rules/always.md", "# no paths: always loads\n")
        self.write(".claude/rules/sdlc-migrations.md", '---\npaths:\n  - "**/migrations/**"\n---\n# plugin policy\n')
        c = self.check("rules paths")  # plugin policy rules waiting for files to exist aren't reported
        self.assertEqual(c["status"], "warn")
        self.assertEqual(c["detail"], "match no files (never load): db.md")

    def test_hostile_rule_paths_finish_fast_and_braces_still_match(self):
        # .sdlc/2026-11-22-s-rule-paths-stall AC-001 (review L3 of 2026-11-22-s-doctor-reads-no-links)
        for i in range(300):
            self.write(f"src/a{i}/b.ts", "")
        self.write("src/api/x.tsx", "")
        self.write(".claude/rules/braces.md", '---\npaths:\n  - "' + "{a,b}" * 30 + 'x"\n---\n# b\n')
        self.write(".claude/rules/stars.md", '---\npaths:\n  - "' + "*" * 60 + 'z"\n  - "' + "**/*" * 12 + 'q"\n---\n# s\n')
        self.write(".claude/rules/api.md", '---\npaths:\n  - "src/{api,web}/**/*.{ts,tsx}"\n---\n# a\n')
        self.write(".claude/rules/db.md", '---\npaths:\n  - "db/{migrate,seed}/**"\n---\n# d\n')
        try:  # a stall fails here, as an assertion, rather than hanging the run
            p = subprocess.run([sys.executable, DOCTOR, "--root", self.root], capture_output=True, encoding="utf-8",
                               errors="replace", env={**os.environ, "CLAUDE_PLUGIN_ROOT": PLUGIN_ROOT}, timeout=20)
        except subprocess.TimeoutExpired:
            self.fail("doctor stalled on the rule paths")
        c = {(x["group"], x["check"]): x for x in json.loads(p.stdout)["checks"]}[("repo", "rules paths")]
        self.assertIn("db.md", c["detail"])  # a plain dead rule is still reported
        self.assertNotIn("api.md", c["detail"])  # braces with ** still match
        self.assertIn("braces.md", c["detail"])  # judged exactly, in linear time: it matches no file
        self.assertIn("stars.md", c["detail"])  # a run of stars is one star: judged, and it matches nothing

    def test_hookify_rules_parse(self):
        self.write(".claude/hookify/ok.md", "---\nname: ok\nenabled: true\nevent: bash\npattern: rm\\s+-rf\naction: warn\n---\nmsg\n")
        self.assertEqual(self.check("hookify rules")["status"], "ok")
        self.write(".claude/hookify.bad.local.md", "---\nname: bad\nenabled: true\nevent: bash\npattern: (unclosed\naction: warn\n---\nmsg\n")
        c, code = self.doctor(expect=1)
        self.assertIn("hookify.bad.local.md", c[("repo", "hookify rules")]["detail"])

    def test_hookify_rules_that_would_never_fire_are_flagged(self):
        rule = "---\nname: r\nenabled: true\nevent: bash\naction: block\nconditions:\n  - field: command\n    operator: {op}\n    pattern: x\n---\nmsg\n"
        self.write(".claude/hookify/r.md", rule.format(op="regex_matc"))
        c, code = self.doctor(expect=1)
        self.assertIn("unknown operator", c[("repo", "hookify rules")]["detail"])

    def test_claude_md_budget(self):
        self.write("CLAUDE.md", "line\n" * 61)
        self.assertEqual(self.check("CLAUDE.md size")["fix"], "/sdlc:knowledge-audit")
        self.write("CLAUDE.md", "line\n" * 60)
        self.assertEqual(self.check("CLAUDE.md size")["status"], "ok")

    def test_claude_hook_tools_are_skipped_in_a_repo_without_claude_code(self):
        self.setup_repo()
        self.lock(hosts=["cursor"])
        checks, _ = self.doctor()
        for name in ("jq", "security-guidance"):
            self.assertEqual(checks[("environment", name)]["status"], "skip", name)

    def security_guidance(self, log=None, **plugins):
        """The security-guidance check's row, with CLAUDE_CONFIG_DIR in the test folder: `plugins` maps a settings
        file (user, project, local) to whether it enables the plugin; `log` is security/log.txt's text."""
        config = self.path("claude-config")
        os.makedirs(config, exist_ok=True)
        files = {"user": os.path.join("claude-config", "settings.json"), "project": ".claude/settings.json",
                 "local": ".claude/settings.local.json"}
        for layer, on in plugins.items():
            self.write(files[layer], json.dumps({"enabledPlugins": {"security-guidance@claude-plugins-official": on}}))
        if log is not None:
            self.write("claude-config/security/log.txt", log)
        return self.doctor(CLAUDE_CONFIG_DIR=config)[0][("environment", "security-guidance")]

    def test_security_guidance_off_warns(self):
        row = self.security_guidance()
        self.assertEqual(row["status"], "warn")
        self.assertIn("off", row["detail"])
        self.assertIn("security-guidance@claude-plugins-official", row["fix"])
        self.assertEqual(self.security_guidance(user=True, local=False)["status"], "warn")  # the local file wins

    def test_security_guidance_on_without_credentials_warns(self):
        log = "".join(f"line {i}\n" for i in range(20)) + "2026-12-11 stop review skipped: no API credentials\n"
        row = self.security_guidance(log=log, user=True)
        self.assertEqual(row["status"], "warn")
        self.assertIn("no API credentials", row["detail"])

    def test_security_guidance_on_with_a_quiet_log_is_ok(self):
        self.assertEqual(self.security_guidance(project=True)["status"], "ok")  # no log yet
        old = "2026-12-01 no API credentials\n" + "".join(f"review ran {i}\n" for i in range(300))
        self.assertEqual(self.security_guidance(log=old, project=True)["status"], "ok")  # past the last 300 lines

    def test_security_guidance_reads_only_the_logs_newest_word(self):
        # every session on the machine writes the one log: another session's skip before a review that ran is not this
        skip, ran = "x Commit review: no API credentials\n", "x Review usage: review=commit model=claude-opus-5-5\n"
        self.assertEqual(self.security_guidance(log=skip + ran, user=True)["status"], "ok")
        self.assertEqual(self.security_guidance(log=ran + skip, user=True)["status"], "warn")
        # 3.29.0 smoke C5: other sessions' (and old vendored copies') turn-end skips came after this repo's review
        stop = "x Stop hook: no API credentials\n"
        self.assertEqual(self.security_guidance(log=ran + stop, user=True)["status"], "ok")

    def test_security_guidance_skips_a_vendored_copys_lines(self):
        # 2026-12-11: rustkey's plugin was pinned to 3.26.1, whose vendored hook logged `no API credentials` after
        # every commit; doctor in the three repos on 3.29.0 read it as security-guidance's word
        plugin = "x Hook called with args: ['/c/plugins/cache/claude-plugins-official/security-guidance/2.0.24/hooks/security_reminder_hook.py']\n"
        vendored = "x Hook called with args: ['/c/plugins/cache/sdlc/sdlc/3.26.1/hooks/security_reminder_hook.py']\n"
        skip, ran = "x Commit review: no API credentials\n", "x Review usage: review=commit model=claude-opus-5-5\n"
        self.assertEqual(self.security_guidance(log=plugin + ran + vendored + skip, user=True)["status"], "ok")
        self.assertEqual(self.security_guidance(log=vendored + skip, user=True)["status"], "ok")
        self.assertEqual(self.security_guidance(log=vendored + skip + plugin + skip, user=True)["status"], "warn")

    def test_agents_md_out_of_date_warns(self):
        self.setup_repo()
        for args in (["add-host", "codex"], ["agents"]):
            self.sc(*args)
        self.assertEqual(self.check("AGENTS.md")["status"], "ok")
        self.write("CLAUDE.md", "Use pnpm.\n")
        self.assertEqual(self.check("AGENTS.md")["status"], "warn")

    def test_agents_md_past_codex_cap_warns(self):
        self.setup_repo()
        self.write("CLAUDE.md", "Keep functions short and name them for what they do.\n" * 700)  # about 36 KiB
        for args in (["add-host", "codex"], ["agents"]):
            done = self.sc(*args)
        self.assertIn("32 KiB", done["warning"])
        c = self.check("AGENTS.md")
        self.assertEqual(c["status"], "warn")
        self.assertIn("misses the end of the sdlc block", c["detail"])

    def test_knowledge_index_links(self):
        self.write("knowledge/conventions/naming.md", "x")
        self.assertIn("no index.md", self.check("knowledge index")["detail"])
        self.write("knowledge/index.md", "- [Naming](conventions/naming.md)\n- [Gone](gotchas/gone.md)\n- [Site](https://x.dev)\n")
        self.assertEqual(self.check("knowledge index")["detail"], "broken links: gotchas/gone.md")

    def test_knowledge_index_links_with_spaces(self):
        self.write("knowledge/deploy runbook.md", "x")
        self.write("knowledge/on call.md", "x")
        self.write("knowledge/index.md", "- [Deploy runbook](deploy%20runbook.md)\n- [On call](<on call.md>)\n"
                   "- [Section](<on call.md#rota>)\n- [Top](#top)\n")
        c = self.check("knowledge index")
        self.assertEqual((c["status"], c["detail"]), ("ok", "3 links resolve"))
        self.write("knowledge/index.md", "- [Gone](<gone file.md>)\n- [Also](also%20gone.md)\n")
        self.assertEqual(self.check("knowledge index")["detail"], "broken links: gone file.md, also%20gone.md")

    def test_repo_files_linked_out_of_the_repo_are_named_not_read(self):
        outside = self.outside_dir()
        texts = {"claude": "secret\n" * 100, "index": "- [Secret](secret-gone.md)\n",
                 "rule": '---\npaths:\n  - "nowhere/**"\n---\n# secret\n',
                 "hookify": "---\nname: s\nenabled: true\nevent: bash\npattern: rm\naction: warn\n---\nsecret\n",
                 "state": "Status: active\nProcess: 3\nCurrent: Stage 2 – Build\n",
                 "fresh": json.dumps({"feature": "secret", "stale": True, "reason": "secret"}), "error": "secret\n"}
        for name, text in texts.items():
            with open(os.path.join(outside, name), "w", encoding="utf-8") as f:
                f.write(text)
        links = {"CLAUDE.md": "claude", "knowledge/index.md": "index", ".claude/rules/linked.md": "rule",
                 ".claude/hookify/linked.md": "hookify", ".sdlc/linked/state.md": "state",
                 ".sdlc/.work/verify-freshness.json": "fresh", ".sdlc/.work/verify-freshness.error": "error"}
        try:  # Windows without the symlink privilege can't make one
            for rel, name in links.items():
                os.makedirs(os.path.dirname(self.path(rel)) or self.root, exist_ok=True)
                os.symlink(os.path.join(outside, name), self.path(rel))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.write(".claude/rules/plain.md", "# no paths: always loads\n")
        c, _ = self.doctor()
        for check, rel in (("CLAUDE.md size", "CLAUDE.md"), ("knowledge index", "knowledge/index.md"),
                           ("rules paths", "linked.md"), ("hookify rules", "linked.md"), ("features", "linked"),
                           ("verify freshness", "verify-freshness.json"),
                           ("verify freshness hook", "verify-freshness.error")):
            row = c[("repo", check)]
            self.assertEqual(row["status"], "warn", (check, row))
            self.assertIn(rel, row["detail"], check)
            self.assertIn("not read", row["detail"], check)
            self.assertNotIn("secret", row["detail"], check)
        self.assertNotIn("100 lines", c[("repo", "CLAUDE.md size")]["detail"])
        self.assertNotIn("active: linked", c[("repo", "features")]["detail"])

    def test_folders_linked_out_of_the_repo_are_named_not_listed(self):
        # AC-001 (review L1 of 2026-11-22-s-doctor-reads-no-links): the outside folder's file names stay out too
        outside = self.outside_dir()
        for name in ("rules/secretname.md", "hookify/secrethook.md"):
            os.makedirs(os.path.dirname(os.path.join(outside, name)), exist_ok=True)
            with open(os.path.join(outside, name), "w", encoding="utf-8") as f:
                f.write("# x\n")
        os.makedirs(self.path(".claude"))
        try:  # Windows without the symlink privilege can't make one
            os.symlink(os.path.join(outside, "rules"), self.path(".claude/rules"), target_is_directory=True)
            os.symlink(os.path.join(outside, "hookify"), self.path(".claude/hookify"), target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        report = json.dumps(self.doctor()[0][("repo", "rules paths")]) + json.dumps(self.doctor()[0][("repo", "hookify rules")])
        self.assertIn(".claude/rules/ (linked", report)
        self.assertIn(".claude/hookify/ (linked", report)
        self.assertNotIn("secret", report)

    def test_unreadable_repo_files_warn_instead_of_crashing(self):
        os.makedirs(self.path(".claude/rules/dir.md"))  # a folder where a file should be
        os.makedirs(self.path(".claude/hookify/dir.md"))  # read by scaffold.team_rules too (review r2 H1)
        self.write("docs/rule.md", '---\npaths:\n  - "nowhere/**"\n---\n# inner\n')
        try:  # Windows without the symlink privilege can't make one
            os.symlink("missing.md", self.path("CLAUDE.md"))  # broken
            os.makedirs(self.path("knowledge"))
            os.symlink("index.md", self.path("knowledge/index.md"))  # loops
            os.symlink(os.path.join("..", "..", "docs", "rule.md"), self.path(".claude/rules/inner.md"))
            os.symlink(".git", self.path("gitlink"))
            os.symlink(os.path.join("..", "..", ".git", "config"), self.path(".claude/hookify/git.md"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        os.makedirs(self.path(".git"), exist_ok=True)
        self.write(".git/config", "---\nname: g\nenabled: true\nevent: bash\npattern: x\naction: warn\n---\nx\n")
        c, _ = self.doctor()  # a report, not a traceback
        for check, rel in (("CLAUDE.md size", "CLAUDE.md"), ("knowledge index", "knowledge/index.md"),
                           ("rules paths", "dir.md"), ("hookify rules", "git.md"), ("hookify rules", "dir.md")):
            row = c[("repo", check)]
            self.assertEqual(row["status"], "warn", (check, row))
            self.assertIn(rel, row["detail"], check)
            self.assertIn("not read", row["detail"], check)
        self.assertIn("match no files (never load): inner.md", c[("repo", "rules paths")]["detail"])  # followed

    def test_feature_state(self):
        self.write(".sdlc/a/state.md", "Status: active\nProcess: 3\nCurrent: Stage 2 – Build\n")
        self.assertEqual(self.check("features")["status"], "ok")
        self.write(".sdlc/b/state.md", "Status: active\nProcess: 3\nCurrent: Stage 1 – Define\n")
        self.write(".sdlc/c/state.md", "# c\n")
        c = self.check("features")
        self.assertEqual(c["status"], "warn")
        self.assertIn("active: a, b", c["detail"])
        self.assertIn("missing Status/Current: c", c["detail"])

    def test_freshness_state(self):
        self.write(".sdlc/.work/verify-freshness.json", json.dumps({"feature": "a", "stale": True, "reason": "x edited"}))
        self.assertEqual(self.check("verify freshness")["detail"], "a: stale: x edited")
        self.write(".sdlc/.work/verify-freshness.json", "{bad")
        self.assertEqual(self.check("verify freshness")["status"], "warn")
        for shape in ("[]", '{"scopes": {"a": 1}}', '{"scopes": [1]}', '"x"', '{"stale": true, "reason": 1}'):
            self.write(".sdlc/.work/verify-freshness.json", shape)  # review r2 M1: a warn row, not a traceback
            self.assertEqual(self.check("verify freshness")["status"], "warn", shape)

    def test_freshness_hook_error_warns(self):
        self.write(".sdlc/.work/verify-freshness.error", "2026-10-23T00:00:00Z AttributeError: boom\n")
        c = self.check("verify freshness hook")
        self.assertEqual(c["status"], "warn")
        self.assertIn("AttributeError: boom", c["detail"])

    def test_doctor_changes_nothing(self):
        self.setup_repo("brownfield")
        before = sorted(os.path.relpath(os.path.join(d, f), self.root) for d, _, fs in os.walk(self.root) for f in fs)
        self.doctor()
        after = sorted(os.path.relpath(os.path.join(d, f), self.root) for d, _, fs in os.walk(self.root) for f in fs)
        self.assertEqual(before, after)

    def test_markdown_output(self):
        # A non-UTF-8 pipe, as on Windows (cp1252), must not crash on the status emoji
        p = subprocess.run([sys.executable, DOCTOR, "--root", self.root, "--format", "md"], capture_output=True,
                           text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertIn("| | Check | Detail | Fix |", p.stdout)
        self.assertIn("failing", p.stdout)


if __name__ == "__main__":
    unittest.main()
