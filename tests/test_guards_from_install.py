"""The guards that hold from install, in every mode (ADR 0046): the destructive-command and secret-value rules
without /sdlc:setup, and a commit that adds a secrets file."""
import os
import subprocess

from helpers import HOOKS, ProjectTestCase, run_hook

KEY = "sk-ant-" + "a1b2c3d4e5" * 3  # the shape the rule reads, not a real key


class PreCase(ProjectTestCase):
    def pre(self, tool, **tool_input):
        code, out, raw, err = run_hook(["python3", os.path.join(HOOKS, "pretooluse.py")],
                                       {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input,
                                        "cwd": self.root}, self.root)
        self.assertEqual(code, 0, err)
        self.assertIsNotNone(out, raw)
        return out

    def denied(self, out):
        return (out.get("hookSpecificOutput") or {}).get("permissionDecision") == "deny"

    def rule(self, name, body):
        self.write(f".claude/hookify/{name}.md", body)


class GuardsFromInstallTest(PreCase):
    def test_the_guards_hold_before_setup(self):
        # 2026-12-22 audit: before /sdlc:setup `rm -rf /`, a force push to main and writing a real key all passed
        for out in (self.pre("Bash", command="rm -rf /"), self.pre("Bash", command="git push --force origin main"),
                    self.pre("Bash", command=f"curl -H 'x-api-key: {KEY}' https://example.invalid"),
                    self.pre("Write", file_path=self.path("src/a.py"), content=f'KEY = "{KEY}"\n')):
            self.assertTrue(self.denied(out), out)
        self.assertEqual(self.pre("Bash", command="rm -rf dist"), {})
        self.assertEqual(self.pre("Write", file_path=self.path("src/a.py"), content="print(1)  # console.log\n"), {})

    def test_the_guards_hold_in_advisory_mode_and_only_they(self):
        self.write_config(mode="advisory")
        self.rule("sdlc-console-log", "---\nname: sdlc-console-log\nenabled: true\nevent: file\naction: block\n"
                  "conditions:\n  - field: new_text\n    operator: regex_match\n    pattern: console\\.log\n---\n\nno\n")
        self.assertTrue(self.denied(self.pre("Bash", command="rm -rf ~")))
        self.assertEqual(self.pre("Write", file_path=self.path("a.js"), content="console.log(1)\n"), {})

    def test_destroying_data_asks_before_setup_and_in_advisory_mode(self):
        for _ in range(2):
            spec = self.pre("Bash", command="dropdb app").get("hookSpecificOutput") or {}
            self.assertEqual(spec.get("permissionDecision"), "ask", spec)
            self.assertEqual(self.pre("Bash", command="psql -c 'select 1'"), {})
            self.write_config(mode="advisory")

    def test_a_projects_own_rule_of_the_same_name_replaces_the_built_in(self):
        self.rule("sdlc-dangerous-rm", "---\nname: sdlc-dangerous-rm\nenabled: false\nevent: bash\naction: block\n"
                  "conditions:\n  - field: command\n    operator: regex_match\n    pattern: never\n---\n\nno\n")
        self.assertEqual(self.pre("Bash", command="rm -rf /"), {})  # the user's file decides
        self.assertTrue(self.denied(self.pre("Bash", command="git push -f origin main")))  # the others still hold


class SecretsCommitTest(PreCase):
    def setUp(self):
        super().setUp()
        self.git = ["git", "-C", self.root, "-c", "user.email=t@t", "-c", "user.name=t"]
        self.write("a.txt", "a\n")
        self.write(".env.development", "PORT=3000\n")
        subprocess.run(self.git + ["init", "-q"], check=True)
        subprocess.run(self.git + ["add", "-A"], check=True)
        subprocess.run(self.git + ["commit", "-qm", "base"], check=True)

    def test_a_commit_that_adds_a_secrets_file_is_refused(self):
        self.write(".env", "TOKEN=x\n")
        subprocess.run(self.git + ["add", ".env"], check=True)
        out = self.pre("Bash", command="git commit -m wip")
        self.assertTrue(self.denied(out), out)
        self.assertIn(".env", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.write_config(mode="advisory")  # in every mode
        self.assertTrue(self.denied(self.pre("Bash", command="git commit -m wip")))

    def test_adding_and_committing_in_one_command_is_refused(self):
        self.write("api/.dev.vars", "TOKEN=x\n")
        for cmd in ("git add -A && git commit -m wip", "git add . ; git commit -m wip",
                    "git add api/.dev.vars && git commit -m wip"):
            self.assertTrue(self.denied(self.pre("Bash", command=cmd)), cmd)
        self.assertEqual(self.pre("Bash", command="git commit -m wip"), {})  # untracked and not added: not in it
        self.assertEqual(self.pre("Bash", command="git commit -m 'Document add and stage'"), {})  # a word, not a command
        self.assertTrue(self.denied(self.pre("Bash", command="git -C . add -A && git commit -m wip")))

    def test_what_is_not_a_new_secrets_file_passes(self):
        self.write(".env.example", "TOKEN=\n")
        self.write(".env.development", "PORT=4000\n")  # already tracked: the repo decided
        self.write("b.txt", "b\n")
        self.assertEqual(self.pre("Bash", command="git add -A && git commit -m more"), {})
        self.write(".gitignore", ".env\n")
        self.write(".env", "TOKEN=x\n")  # ignored: `git add -A` leaves it
        self.assertEqual(self.pre("Bash", command="git add -A && git commit -m more"), {})
        self.assertEqual(self.pre("Bash", command="git status"), {})
