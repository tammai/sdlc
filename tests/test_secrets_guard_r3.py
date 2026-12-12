"""The secrets guard's review round 3 cases (security G1, G4, G6, G10, G15). Every secrets file here is a
placeholder."""
from test_secrets_guard import PLACEHOLDER, GuardCase


class Round3(GuardCase):
    secrets = (".env",)

    def test_git_pathspecs_match_from_the_top(self):
        # G1: a git exclude pathspec without a `/` matches only at the top of the tree
        self.write("apps/api/.dev.vars", PLACEHOLDER)
        self.assertBash(["git grep --no-index -n KEY -- ':!.dev.vars*' ':!.env*'"],
                        ["git grep --no-index -n KEY -- ':!.env*' ':!apps/api/.dev.vars*'",
                         "git grep --no-index -n KEY -- ':!*.env*' ':!*.dev.vars*'"])

    def test_option_letters_and_values(self):
        # G4: --color takes no separate value; G6: an attached value hides no quiet letter; G10: a value is no path
        self.assertBash(
            ["grep --color KEY .env", "rg -uu -elocal", "git grep --no-index -eurl",
             "git grep --no-index --threads 4 KEY", "rg -uu -nC 2 KEY", "find . -type f | xargs --max-args 1 cat"],
            ["grep --color=auto KEY src/app.py", "rg -uu -l KEY", "git grep --no-index -l KEY"])


class PastTheCapReason(GuardCase):
    secrets = ()

    def test_the_reason_names_the_cap_only_for_the_search_it_stopped(self):
        # G15
        self.write("a/b/c/d/e/f/g/h/i.txt", "x\n")
        out, _ = self.call("Bash", command="grep -rn x .")
        self.assertIn("more than the guard can walk", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.write(".env", PLACEHOLDER)
        out, _ = self.call("Bash", command="grep -rn x src; cat .env")
        self.assertNotIn("can walk", out["hookSpecificOutput"]["permissionDecisionReason"])
