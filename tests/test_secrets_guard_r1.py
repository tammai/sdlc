"""The secrets guard's review round 1 cases (security S1-S4, S7, S8; code review C1-C11): commonplace spellings that
leaked a secrets file or were denied without printing one. Every secrets file here is a placeholder."""
import os
import time

from test_secrets_guard import PLACEHOLDER, GuardCase


class Leaks(GuardCase):
    secrets = (".env",)

    def test_filters_judged_on_their_whole_pattern_and_branches(self):
        # S1, C4: a path filter for another folder, and a pruned branch, keep nothing out
        self.assertBash(
            ["find . -type f -not -path '*/node_modules/*' -exec grep -n TODO {} +",
             "find . -type f ! -path './.git/*' | xargs grep TODO",
             "find . -path ./node_modules -prune -o -type f -exec grep -n TODO {} +",
             "find . -name node_modules -prune -o -type f -print | xargs grep TODO",
             "find . -name node_modules -prune -o -type f -exec cat {} +",
             "rg -uu TODO -g '!node_modules/**'",
             "find . -iname '.ENV' -exec cat {} +"],
            ["find . -name '*.py' -o -name '*.js' | xargs grep x",
             "find . -path ./node_modules -prune -o -name '*.py' -print | xargs grep x",
             "find . -type f -not -path './.env' -exec cat {} +",
             "find . -type f -not -iname '.ENV*' -exec cat {} +",
             "rg -uu x -g '!.env*'"])

    def test_powershell_paths_globs_and_recursion(self):
        # S2, C1, C6: a backslash is a separator there, `*` matches dotfiles, and gci -Recurse | sls is grep -r
        denied = ["Get-Content .\\.env", "gc .\\.env", "cat .\\.env", "type .\\.env", "Get-Content C:\\app\\.env",
                  "Select-String -Path .\\.env -Pattern KEY", "sls -Path .env KEY", "Get-Content *",
                  "Select-String KEY *", "Get-ChildItem -Recurse -File | Select-String TODO",
                  "gci -r | sls TODO", "findstr /s /i TODO *.*"]
        allowed = ["Get-ChildItem -Recurse", "Get-Content src\\app.py", "Test-Path .env",
                   "Get-ChildItem -Recurse -Filter *.py | Select-String TODO", "Select-String TODO src\\app.py",
                   "findstr /s TODO *.py"]
        self.assertBash(denied, allowed, tool="PowerShell")
        self.assertBash(["pwsh -c \"Get-Content .\\.env\"", "cmd /c type .env", "cmd /c \"findstr /s KEY *\""],
                        ["cmd /c dir"])

    def test_positive_globs_and_git_grep_reach_ignored_files(self):
        # C2, C3: a positive rg glob overrides the ignore rules; so do git grep's --no-index and --no-exclude-standard
        self.assertBash(
            ["rg -g .env KEY", "rg --glob=.env* KEY", "rg -g '*' KEY", "git grep --no-index KEY",
             "git grep --untracked --no-exclude-standard KEY"],
            ["rg -g '*.py' KEY", "git grep KEY", "git grep --untracked KEY", "git grep --no-index --exclude-standard KEY",
             "git grep --no-index KEY -- ':!.env*'"])
        self.assertEqual(self.decision("Grep", pattern="KEY", glob=".env*"), "deny")
        self.assertEqual(self.decision("Grep", pattern="KEY", path=".", glob="*"), "deny")
        self.assertIsNone(self.decision("Grep", pattern="KEY", glob="*.py"))

    def test_wrappers_and_shells(self):
        # S3, C5
        self.assertBash(
            ["timeout 60 grep -rn TODO .", "timeout -k 5 120 rg -uu TODO", "nice -n 10 cat .env",
             "sudo -u app cat .env", "env -u HOME cat .env", "watch -n 2 cat .env", "stdbuf -oL cat .env",
             "bash -lc 'grep -rn TODO .'", "sh -ec 'cat .env'", "zsh -xc 'cat .env'"],
            ["timeout 60 ls -la .env", "sudo -u app ls .env", "bash -lc 'ls -la'"])

    def test_folders_the_guard_cant_resolve_and_subshells(self):
        # C7: an unknown cd target keeps the folder; a subshell's cd ends with it
        self.write("src/.keep", "")
        self.assertBash(
            ["(cd src && ls); grep -rn KEY .", "cd \"$(git rev-parse --show-toplevel)\" && grep -rn KEY .",
             "cd $REPO && grep -rn KEY ."],
            ["cd src && grep -rn KEY ."])

    def test_here_docs_and_numbered_redirects(self):
        # C11
        self.assertBash(["bash <<EOF\ncat .env\nEOF", "bash <<< 'cat .env'", "cat 0<.env", "sort 0< .env"],
                        ["cat <<EOF\n.env\nEOF"])


class NoContentPrinted(GuardCase):
    secrets = (".env",)

    def test_writes_checks_and_names_only(self):
        # S4, S8, C10: these print no secret value
        self.assertBash(
            ["sed -n p .env", "git log -p -- .env", "grep -rn TODO .", "grep -o KEY .env"],
            ["grep -F .env .gitignore", "grep -E '.env' README.md", "rg -F .env src/app.py",
             "sed -i 's/^PORT=.*/PORT=3000/' .env", "sed -i.bak 's/a/b/' .env", "grep -q KEY .env",
             "grep -c KEY .env", "grep -l KEY .env", "grep -rl TODO .", "rg -uu --files", "rg -l -uu TODO",
             "wc -l < .env", "git log --oneline -- .env", "grep -r KEY src/*.py", "grep -r KEY nowhere"])

    def test_an_exclude_file_that_never_ends_doesnt_hang(self):
        # S7: only a regular file is read
        start = time.monotonic()
        self.assertEqual(self.decision("Bash", command="grep -r x . --exclude-from=/dev/zero"), "deny")
        self.assertLess(time.monotonic() - start, 10)


class BigTree(GuardCase):
    secrets = ()

    def setUp(self):
        super().setUp()
        for d in range(60):  # 6,000 files: past the old 5,000-entry cap
            folder = self.path(f"pkg/m{d}")
            os.makedirs(folder)
            for n in range(100):
                open(os.path.join(folder, f"f{n}.txt"), "w").close()

    def test_a_big_tree_without_secrets_is_searched(self):
        # S9, C8: the walk names only files it found, shallow first
        self.assertBash([], ["grep -rn TODO ."])
        self.write(".env", PLACEHOLDER)
        self.assertBash(["grep -rn TODO ."], ["grep -rn TODO . --exclude='.env*'"])
        out, _ = self.call("Bash", command="grep -rn TODO .")
        self.assertIn("would print .env into", out["hookSpecificOutput"]["permissionDecisionReason"])
