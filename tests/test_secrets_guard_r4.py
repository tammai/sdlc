"""The secrets guard's follow-up todos (2026-12-12-m-gh-207-secrets-guard): secrets files found through git instead of
a bounded walk, and the review tickets that change filed. Every secrets file here is a placeholder."""
import os
import tempfile

from helpers import HOOKS, git, rmtree, run_hook
from test_secrets_guard import ENV, HOOK, PLACEHOLDER, GuardCase


class GitRepo(GuardCase):
    """A project that is a git repo with .env* and secrets/ ignored, its files committed."""
    secrets = ()

    def setUp(self):
        super().setUp()
        self.write(".gitignore", ".env*\n.dev.vars*\nsecrets/\nnode_modules/\n")
        git(self.root, "init", "-q")
        self.addCleanup(rmtree, self.path(".git"))
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "init")


class FoundThroughGit(GitRepo):
    def test_a_deep_repo_is_listed_not_walked(self):
        # owner todo: past the walk's depth, git lists every file, so a repo without a secrets file passes
        self.write("a/b/c/d/e/f/g/h/i.txt", "x\n")
        git(self.root, "add", ".")
        self.write("a/b/c/d/e/f/g/h/new.txt", "x\n")  # untracked, not ignored
        self.assertBash([], ["grep -rn x .", "rg -uu x", "find . -type f -exec cat {} +"])

    def test_a_deep_secrets_file_is_found_without_the_cap(self):
        self.write("a/b/c/d/e/f/g/h/.env", PLACEHOLDER)
        out, _ = self.call("Bash", command="grep -rn x .")
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn(".env", reason)
        self.assertNotIn("can walk", reason)
        self.assertIsNone(self.decision("Bash", command="grep -rn x . --exclude='.env*'"))

    def test_ignored_folders_nested_repos_and_tracked_files(self):
        self.write("secrets/deep/.dev.vars", PLACEHOLDER)  # inside an ignored folder: walked
        self.assertBash(["grep -rn x .", "grep -rn x secrets"], ["grep -rn x . --exclude='.dev.vars*'"])
        os.remove(self.path("secrets/deep/.dev.vars"))
        self.write("vendored/.env", PLACEHOLDER)  # a nested repo: listed by its own git
        git(self.path("vendored"), "init", "-q")
        self.addCleanup(rmtree, self.path("vendored/.git"))
        self.assertBash(["grep -rn x ."], ["grep -rn x src"])
        os.remove(self.path("vendored/.env"))
        self.write("config/.env.ci", PLACEHOLDER)  # tracked despite the ignore rule
        git(self.root, "add", "-f", "config/.env.ci")
        self.assertBash(["grep -rn x ."], ["grep -rn x src"])

    def test_from_a_subfolder_and_from_inside_an_ignored_folder(self):
        self.write("secrets/.env", PLACEHOLDER)
        out, _ = self.call("Bash", cwd=self.path("secrets"), command="grep -rn x .")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        out, _ = self.call("Bash", cwd=self.path("src"), command="grep -rn x .")
        self.assertEqual(out, {})

    def test_an_unknown_cd_from_a_subfolder_searches_from_the_top(self):
        # N5: `cd "$X"` may go anywhere; the widest folder the guard knows is the work tree's top
        self.write(".env", PLACEHOLDER)
        out, _ = self.call("Bash", cwd=self.path("src"), command="cd \"$ROOT\" && grep -rn x .")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        out, _ = self.call("Bash", cwd=self.path("src"), command="grep -rn x .")
        self.assertEqual(out, {})

    def test_without_git_the_walk_still_fails_closed(self):
        # git missing: the bounded walk, as before
        self.write("a/b/c/d/e/f/g/h/i.txt", "x\n")
        empty = tempfile.mkdtemp()
        self.addCleanup(os.rmdir, empty)
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "grep -rn x ."},
                   "cwd": self.root}
        code, out, raw, err = run_hook(HOOK, payload, self.root, env_extra=dict(ENV, PATH=empty))
        self.assertEqual(code, 0, err)
        self.assertIn("more than the guard can walk", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_past_the_git_budget_the_walk_takes_over(self):
        # a hook past its 10 s lets the tool call through: git calls share one budget, then the walk (fails closed)
        import sys
        sys.path.insert(0, HOOKS)
        import secrets_guard
        self.addCleanup(secrets_guard._git_deadline.__setitem__, 0, secrets_guard._git_deadline[0])
        secrets_guard._git_deadline[0] = None
        self.assertIsNotNone(secrets_guard._git_list(self.root))
        secrets_guard._git_deadline[0] = secrets_guard.time.monotonic() - 1
        self.assertIsNone(secrets_guard._git_list(self.root))


class Tickets(GuardCase):
    secrets = (".env",)

    def test_a_find_list_through_filter_stages(self):
        # S6, N1: the list goes on through filters, a substitution, a read loop and a PowerShell script block
        self.assertBash(
            ["find . -type f | grep -v node_modules | xargs cat", "find . -type f | sort | head -50 | xargs grep x",
             "cat $(find . -type f)", "grep x $(find . -type f)",
             "find . -type f | while read f; do cat \"$f\"; done"],
            ["find . -name '*.py' | grep -v test | xargs cat", "cat $(find . -name '*.py')",
             "find . -type f | grep -v x | wc -l", "echo $(find . -type f)"])
        self.assertBash(
            ["gci -r | % { gc $_ }", "Get-ChildItem -Recurse | ForEach-Object { Get-Content $_.FullName }",
             "gci -r | ? { $_.Length -lt 100 } | % { gc $_ }"],
            ["gci -r -Filter *.py | % { gc $_ }", "gci -r | % { $_.Name }"], tool="PowerShell")

    def test_popd_cd_dash_and_an_unknown_cd_from_a_subfolder(self):
        # N5 (the unknown `cd` from a subfolder: FoundThroughGit, since the top comes from git)
        out, _ = self.call("Bash", cwd=self.path("src"), command="cd .. && cd - && grep -rn x .")
        self.assertEqual(out, {})
        self.assertBash(["pushd src && popd && grep -rn x .", "cd src && cd - && grep -rn x .",
                         "pushd src; pushd ..; popd; popd; grep -rn x ."],
                        ["pushd . && cd src && grep -rn x .", "cd src && cd - && cd src && grep -rn x ."])

    def test_the_grep_tool_names_only(self):
        # L1: names or counts print no contents; content mode, or a mode not given, still denies (AC-004)
        for mode in ("files_with_matches", "count"):
            with self.subTest(mode=mode):
                self.assertIsNone(self.decision("Grep", pattern="KEY", path=".env", output_mode=mode))
                self.assertIsNone(self.decision("Grep", pattern="KEY", glob=".env*", output_mode=mode))
        self.assertEqual(self.decision("Grep", pattern="KEY", path=".env", output_mode="content"), "deny")
        self.assertEqual(self.decision("Grep", pattern="KEY", path=".env"), "deny")

    def test_other_recursive_searchers(self):
        # security r2 L2
        self.assertBash(
            ["ag -u KEY", "ag --unrestricted KEY", "ag --hidden -U KEY", "ugrep -r KEY .", "ug -rn KEY",
             "ack KEY", "rgrep KEY .", "ugrep KEY .env", "ack KEY .env"],
            ["ag KEY", "ag --hidden KEY", "ag -u -l KEY", "ugrep -r KEY src", "ugrep -rl KEY .", "ack -l KEY",
             "ack KEY src", "rgrep KEY src", "ugrep -r KEY . --exclude='.env*'"])

    def test_find_filters_after_exec_or_a_comma(self):
        # G5: a filter after the reader runs too late to keep the file out; `,` starts a list of its own
        self.assertBash(
            ["find . -type f -exec cat {} \\; -name '*.py'", "find . -name '*.py' , -exec cat {} +",
             "find . -type f -exec cat {} + -not -name '.env*'"],
            ["find . -name '*.py' -exec cat {} \\; -print", "find . -not -name '.env*' -exec cat {} +"])

    def test_find_exec_a_shell_that_only_lists(self):
        # G7
        self.assertBash(["find . -exec sh -c 'cat \"$1\"' _ {} \\;", "find . -exec bash -c 'ls; head \"$1\"' _ {} \\;"],
                        ["find . -exec sh -c 'ls -l \"$1\"' _ {} \\;", "find . -type f -exec sh -c 'wc -l \"$1\"' _ {} +"])

    def test_powershell_semicolon_after_gci(self):
        # G8: a reader given its own path reads that, not the listing
        self.assertBash(["gci -r | gc", "gci -r | sls KEY", "gci -r | Select-String -Pattern KEY"],
                        ["gci -r; gc src\\app.py", "Get-ChildItem -Recurse; Select-String KEY src\\app.py",
                         "gci -r | sls KEY -Path src\\app.py"], tool="PowerShell")

    def test_a_here_doc_reader_ends_with_its_line(self):
        # G12
        self.assertBash(["bash <<'EOF'\ncat .env\nEOF", "bash <<'A'\necho\nA\nbash <<'B'\ncat .env\nB"],
                        ["bash <<'A'\necho hi\nA\ncat <<'B'\ncat .env\nB"])

    def test_powershell_colon_parameters_and_repeated_unrestricted(self):
        # G13
        self.assertBash(["Get-Content -Path:.env", "gc -LiteralPath:.\\.env", "Select-String -Path:.env KEY"],
                        ["Get-Content -Path:src\\app.py"], tool="PowerShell")
        self.assertBash(["rg --unrestricted --unrestricted KEY", "rg -u --unrestricted KEY"],
                        ["rg --unrestricted KEY"])
