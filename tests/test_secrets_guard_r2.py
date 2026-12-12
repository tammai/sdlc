"""The secrets guard's review round 2 cases (security H1, M1-M5, L1; code N2-N4, N6, N7). Every secrets file here is
a placeholder."""
from test_secrets_guard import GuardCase


class Round2(GuardCase):
    secrets = (".env",)

    def test_globs_read_as_rg_and_gitignore_read_them(self):
        # H1, N4: `**/` also matches the root, braces expand, a folder glob covers what is inside it
        self.assertBash(
            ["rg -g '**/.env' KEY", "rg -g '**/*' KEY", "rg -g '{.env,.env.local}' KEY", "rg -g '*.{env,ts}' KEY",
             "rg -uu KEY -g '!**/node_modules/**'", "rg -uu KEY -g '!/src/**'"],
            ["rg -uu KEY -g '!**/.env*'", "rg -uu KEY -g '!{.env,.env.*}'", "rg -g '**/*.py' KEY",
             "rg -g 'src/**' KEY", "rg --iglob '*.PY' KEY", "rg -uu KEY -g '!.ENV' --iglob '!.Env'"])
        for glob in ("**/.env*", "**/*", "{.env,x}", ".e*"):
            with self.subTest(glob=glob):
                self.assertEqual(self.decision("Grep", pattern="KEY", glob=glob), "deny")
        for glob in ("**/*.py", "*.{py,ts}", "src/**"):
            with self.subTest(glob=glob):
                self.assertIsNone(self.decision("Grep", pattern="KEY", glob=glob))

    def test_find_groups_and_exec_targets(self):
        # M1: a negated group excludes each of its tests; M4: a wrapper or shell hides no reader; M2: names only
        self.assertBash(
            ["find . -type f -not \\( -name '*.png' -o -name '*.jpg' \\) -exec grep -n TODO {} +",
             "find . -type f -exec sh -c 'cat \"$1\"' _ {} \\;", "find . -exec timeout 5 cat {} +",
             "find . -type f | xargs -I{} sh -c 'grep KEY {}'", "find . -type f -exec grep -o TODO {} +"],
            ["find . \\( -name '*.py' -o -name '*.js' \\) -exec grep -n TODO {} +",
             "find . -type f -not \\( -name '.env*' -o -name '*.png' \\) -exec cat {} +",
             "find . -type f -exec grep -l TODO {} +", "find . -name '*.py' -exec grep -o x {} +"])

    def test_option_values_are_not_operands(self):
        # M3, N3, N2, M5: an option's value is neither the pattern nor a path, nor a letter of a flag
        self.assertBash(
            ["rg -uu --color never TODO", "rg --hidden --no-ignore -d 3 TODO", "grep -r --binary-files text TODO",
             "grep -drecurse x .", "grep -elocal .env"],
            ["grep -A 3 .env README.md", "rg -t ts '.env' src", "rg -t py .env", "grep -C 2 -F .env src/app.py"])

    def test_powershell_parameters_per_command_and_sorting(self):
        # N6: -s is Select-String's -SimpleMatch, never a value parameter; L1: sorting a listing reads nothing
        self.assertBash(["Select-String -s KEY .env", "sls -SimpleMatch KEY .env"],
                        ["Get-ChildItem -Recurse | Sort-Object Length", "gci -r | sort Length"], tool="PowerShell")

    def test_a_shell_reading_a_here_doc_through_a_pipe(self):
        # N7
        self.assertBash(["bash <<'EOF' | tee log\ncat .env\nEOF"], ["cat <<'EOF' | tee log\ncat .env\nEOF"])


class PastTheCap(GuardCase):
    secrets = ()

    def test_a_scope_too_big_to_walk_is_denied(self):
        # owner decision in round 3: past the walk's cap with nothing found, it fails closed
        self.write("a/b/c/d/e/f/g/h/i.txt", "x\n")
        self.assertBash(["grep -rn x .", "rg -uu x"],
                        ["grep -rn x . --exclude='.env*' --exclude='.dev.vars*'", "grep -rn x . --include='*.py'",
                         "grep -rn x src", "cat .*"])
        out, _ = self.call("Bash", command="grep -rn x .")
        self.assertIn("more than the guard can walk", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_a_scope_walked_whole_is_judged_by_what_it_holds(self):
        self.write("a/b/c/d/i.txt", "x\n")
        self.assertBash([], ["grep -rn x .", "rg -uu x"])
