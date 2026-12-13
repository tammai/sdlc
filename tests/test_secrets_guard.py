"""The secrets guard (issue #207): hooks/pretooluse.py denies a call that would print a local secrets file (.env*,
.dev.vars*) into chat, by a recursive search that never names it or a read that does. Every secrets file here is a
placeholder in a temporary project."""
import json
import os
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook, write_config

PLACEHOLDER = "PLACEHOLDER_KEY=not-a-secret\n"
HOOK = [sys.executable, os.path.join(HOOKS, "pretooluse.py")]
ENV = {"PYTHONUTF8": "1"}


class GuardCase(ProjectTestCase):
    secrets = (".dev.vars",)

    def setUp(self):
        super().setUp()
        for name in self.secrets:
            self.write(name, PLACEHOLDER)
        self.write("src/app.py", "print('hi')\n")

    def call(self, tool, cwd=None, **tool_input):
        cwd = cwd or self.root
        code, out, raw, err = run_hook(HOOK, {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input,
                                        "cwd": cwd}, cwd, env_extra=ENV)
        self.assertEqual(code, 0, err)
        return out or {}, raw

    def decision(self, tool, **tool_input):
        out, _ = self.call(tool, **tool_input)
        return (out.get("hookSpecificOutput") or {}).get("permissionDecision")

    def assertBash(self, denied, allowed, tool="Bash"):
        for cmd in denied:
            with self.subTest(denied=cmd):
                self.assertEqual(self.decision(tool, command=cmd), "deny")
        for cmd in allowed:
            with self.subTest(allowed=cmd):
                self.assertIsNone(self.decision(tool, command=cmd))


class RecursiveSearch(GuardCase):
    secrets = (".dev.vars", ".env")

    def test_recursive_grep(self):
        self.assertBash(
            ["grep -rn SECRET .", "grep -R x", "grep --recursive x .", "grep -d recurse x .",
             "grep --directories=recurse x .", "grep -rn x . | head", "cd src && grep -rn x ..",
             "egrep -ri x .", "grep -rn x . --exclude=.dev.vars*"],  # .env is still in
            ["grep -rn x . --exclude=.dev.vars* --exclude=.env*", "grep -rn x . --exclude='.[ed]*'",
             "grep x src/app.py", "grep -rn x src"])

    def test_ripgrep_without_ignores(self):
        self.assertBash(
            ["rg --hidden --no-ignore x", "rg -uu x", "rg -uuu x", "rg --hidden --no-ignore-vcs x",
             "rg -u --hidden x", "rg -. --no-ignore x", "rg -uu x -g '!.dev.vars*'"],
            ["rg x", "rg --hidden x", "rg --no-ignore x", "rg -uu x -g '!.dev.vars*' -g '!.env*'",
             "rg -uu x src"])

    def test_find_running_a_reader(self):
        self.assertBash(
            ["find . -type f -exec grep x {} +", "find . -exec cat {} \\;", "find . -execdir head {} \\;",
             "find . -ok strings {} \\;", "find . -type f | xargs grep x", "find . -type f -print0 | xargs -0 cat",
             "find . -name '.*' -exec cat {} +"],
            ["find . -name '*.py' -exec grep x {} +",
             "find . -type f -not -name '.dev.vars*' -not -name '.env*' -exec cat {} +",
             "find . -type f ! -name '.*' -exec cat {} +", "find . -name '*.py' | xargs grep x",
             "find . -type f -exec ls -l {} +", "find . -type f", "find src -type f -exec cat {} +"])

    def test_deny_reason_names_alternatives(self):
        out, raw = self.call("Bash", command="grep -rn SECRET .")
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        for word in ("Grep tool", "rg", "git grep"):
            self.assertIn(word, reason)
        # rg and git grep come first: a session may have no Grep tool (Claude Code 2.1.346, 3.30.0 smoke)
        self.assertLess(reason.index("`git grep`"), reason.index("Grep tool"))
        self.assertIn("where the session has one", reason)
        self.assertTrue(raw.isascii(), raw)


class NamedReads(GuardCase):
    secrets = (".dev.vars", ".env", ".env.local")

    def setUp(self):
        super().setUp()
        self.write(".env.example", "KEY=\n")
        self.write(".dev.vars.sample", "KEY=\n")

    def test_dotfile_globs_and_named_reads(self):
        self.assertBash(
            ["cat * .*", "head -n 50 .*", "tail .*", "less .*", "shopt -s dotglob; cat *", "cat .e*",
             "cat .dev.vars", "head .env.local", "grep KEY .dev.vars", "sort < .env", "bash -c \"cat .dev.vars\"",
             "git show HEAD:.env", "cat ./.dev.vars", "cat \"$PWD/.env\"", "cat src/../.env", "echo $(cat .env)",
             "sudo cat .env", "env X=1 cat .env", "awk 1 .env", "base64 .dev.vars", "cat .env*"],
            ["cat *", "head src/app.py"])
        self.assertEqual(self.decision("PowerShell", command="Get-Content .env"), "deny")
        self.assertEqual(self.decision("Monitor", command="tail -f .env.local", description="d"), "deny")
        self.assertEqual(self.decision("Read", file_path=self.path(".dev.vars")), "deny")
        self.assertEqual(self.decision("Read", file_path=".env.local"), "deny")
        self.assertEqual(self.decision("Grep", pattern="KEY", path=".env"), "deny")

    def test_metadata_and_examples_allowed(self):
        self.assertEqual(self.decision("Bash", command="cat .env"), "deny")  # the guard is on in this project
        self.assertBash(
            [],
            ["ls -la .dev.vars", "stat .env", "test -f .dev.vars", "[ -f .env ]", "git check-ignore -v .dev.vars",
             "cp .env.example .env", "echo X=1 >> .env.local", "rg x", "git grep x", "cat .env.example",
             "cat .dev.vars.sample", "git status", "git commit -m 'stop using grep -r on .env'",
             "ls -a", "wc -l src/app.py"])
        self.assertIsNone(self.decision("Grep", pattern="KEY"))
        self.assertIsNone(self.decision("Grep", pattern="KEY", path="src"))
        self.assertIsNone(self.decision("Read", file_path=self.path(".env.example")))
        self.assertIsNone(self.decision("Read", file_path=self.path("src/app.py")))


class Scope(GuardCase):
    secrets = ()

    def test_silent_without_a_secrets_file(self):
        self.assertBash([], ["grep -rn x .", "cat .*", "rg -uu x", "find . -exec cat {} +"])
        self.write(".env.example", "KEY=\n")
        self.assertBash([], ["grep -rn x .", "cat .*"])
        self.write("apps/api/.dev.vars", PLACEHOLDER)
        self.assertBash(["grep -rn x .", "grep -rn x apps"], ["grep -rn x src", "cat .*"])

    def test_every_mode_and_fails_open(self):
        self.write(".env", PLACEHOLDER)
        self.assertEqual(self.decision("Bash", command="grep -rn x ."), "deny")  # no .sdlc/ here
        write_config(self.root, mode="advisory")
        self.assertEqual(self.decision("Bash", command="grep -rn x ."), "deny")
        self.assertEqual(self.decision("Read", file_path=".env"), "deny")
        code, out, raw, err = run_hook(HOOK, "not json", self.root, env_extra=ENV)
        self.assertEqual((code, raw), (0, ""), err)
        # a command the lexer can't read is allowed, not a crash
        self.assertIsNone(self.decision("Bash", command="cat \"unterminated"))


class Wiring(GuardCase):
    def test_read_and_grep_reach_the_guard_only(self):
        with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as f:
            pre = json.load(f)["hooks"]["PreToolUse"]
        [matcher] = [e["matcher"] for e in pre if any("pretooluse.py" in h.get("command", "") for h in e["hooks"])]
        self.assertTrue({"Read", "Grep", "Bash", "PowerShell", "Monitor"} <= set(matcher.split("|")), matcher)
        self.write(".claude/hookify.all.local.md",
                   "---\nname: all-rule\nenabled: true\nevent: all\naction: block\nconditions:\n"
                   "  - field: file_path\n    operator: contains\n    pattern: app.py\n---\nblocked by an all rule\n")
        out, raw = self.call("Read", file_path=self.path("src/app.py"))
        self.assertEqual(out, {}, raw)

    def test_rule_and_docs(self):
        def read(rel):
            with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
                return f.read()
        for rel in ("templates/project/rules/sdlc.md", "templates/project/advisory/sdlc.md"):
            text = read(rel)
            with self.subTest(rule=rel):
                for word in ("Grep` tool", "`rg`", "`git grep`", "never `grep -r`"):
                    self.assertIn(word, text)
        hooks = read("docs/wiki/Hooks.md")
        for word in ("secrets-guard", "best effort", "fails open", "dev and production credentials"):
            self.assertIn(word, hooks)


if __name__ == "__main__":
    unittest.main()
