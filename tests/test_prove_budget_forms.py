"""hooks/prove_budget.py in Review: a harmless command isn't refused for how it is written (`time`, a hash beside a
read, a variable set in front, one step per line), and none of those forms lets a slow step run without its limit."""
import json
import os
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook
from test_prove_budget import NEEDS_TIMEOUT, STATE

sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import prove_budget as pb  # noqa: E402

HOOK = ["python3", os.path.join(HOOKS, "prove_budget.py")]
SCRIPTS = os.path.join(PLUGIN_ROOT, "scripts")
KILL = r"g?timeout -k 5 120 "


@NEEDS_TIMEOUT
class CommandFormsTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}}))

    def call(self, command, **tool_input):
        self.write(".sdlc/login/state.md", STATE.format(stage=3))
        payload = {"hook_event_name": "PreToolUse", "cwd": self.root, "tool_name": "Bash",
                   "tool_input": {"command": command, **tool_input}}
        code, out, raw, err = run_hook(HOOK, payload, self.root)
        self.assertEqual(code, 0, err)
        return (out or {}).get("hookSpecificOutput", {})

    def denied(self, command, **tool_input):
        self.assertEqual(self.call(command, **tool_input).get("permissionDecision"), "deny", command)

    def test_the_projects_command_keeps_its_name_when_timed_or_beside_reads(self):
        for cmd in ("cd app; time npm test 2>&1 | tail -30", "CI=1 npm test", "time CI=1 npm test",
                    "npm test 2>&1 | tail -20; python3 --version; git status --short",
                    "cat -n a.js\nnpm test | tail -5\ngit diff --stat", "A=1; npm test"):
            self.assertEqual(self.call(cmd), {}, cmd)
        self.denied("npm test; time node probe.js")
        self.denied("npm test\nsleep 900")
        self.denied("time node probe.js", run_in_background=True)

    def test_more_reads_chain_untimed(self):
        for cmd in ("git ls-tree -r abc && git hash-object a.py; shasum -a 256 a.py", "git -C app rev-parse HEAD:a.py",
                    "sort a | uniq -c; diff a b; stat a", "mkdir -p x; date", "# what changed\ngit log -3\n\nls",
                    "echo 'a\nb $(c) `d` <<e'; ls"):
            self.assertEqual(self.call(cmd), {}, cmd)

    def test_a_loop_of_reads_over_named_files_runs_and_any_other_loop_is_refused(self):
        # Refused for reviewers in 3.35.x smoke sessions (12 of 61): each ends on its own, as the same reads chained do
        for cmd in ('for f in index.js test/a.test.js package.json; do echo "=================== $f"; cat -n "$f"; done',
                    'for f in .claude/rules/*.md docs/sdlc/constitution.md\ndo\n  cat -n "$f" | head -40\ndone',
                    "for t in 1587d0ea 89bd153b; do git show $t:index.js | shasum -a 256; done; shasum -a 256 index.js",
                    "for d in a b; do for f in x y; do wc -l $d/$f; done; done; git status --short"):
            self.assertEqual(self.call(cmd), {}, cmd)
        for cmd in ("for f in a b; do node probe.js $f; done",  # a slow step in a loop: its limit would be per turn
                    "for d in a b; do for f in x y; do cat $f; done; node probe.js; done",
                    "while true; do cat a; done", "for f in a b; do cat $f; done > out.txt",
                    "until grep -q done log; do sleep 3; done", "for ((;;)); do cat a; done"):
            self.denied(cmd)

    def test_find_and_check_ignore_are_reads_unless_find_acts(self):
        # refused beside the project's test command in 3.35.x sessions
        for cmd in ("npm test 2>&1 | tail -30; find docs knowledge .claude -type f | head -50",
                    "git check-ignore -v .env; find . -name '*.md' -newer a.md"):
            self.assertEqual(self.call(cmd), {}, cmd)
        for cmd in ("find . -name '*.tmp' -delete", "find . -type f -exec node probe.js {} +", "find . -ok rm {} ;"):
            self.assertIn("timeout", json.dumps(self.call(cmd)), cmd)  # an action runs or removes: it keeps its limit

    def test_a_long_suite_recorded_under_its_own_name_is_the_projects(self):
        # guildboard, 2026-12-24: `pnpm test:e2e` (47 browser tests) was killed at 120 s, leaving its web server running
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "pnpm test"}}))
        self.assertIn("timeout", json.dumps(self.call("pnpm test:e2e")))
        self.assertNotIn("additionalContext", self.call("pnpm test:e2e", timeout=120000))
        self.assertIn("killed at 120 s", self.call("pnpm test:e2e", timeout=600000)["additionalContext"])
        reason = self.call("pnpm test:e2e", run_in_background=True)["permissionDecisionReason"]
        self.assertIn("`commands`", reason)  # says where a suite of the project's own is recorded
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "pnpm test", "e2e": "pnpm test:e2e"}}))
        for cmd in ("pnpm test:e2e", "pnpm test:e2e --reporter=dot 2>&1 | tail -20"):
            self.assertEqual(self.call(cmd), {}, cmd)
        self.assertEqual(self.call("pnpm test:e2e", run_in_background=True), {})
        import scaffold  # noqa: PLC0415
        steps = [s["step"] for s in scaffold.verify_plan({"commands": {"test": "pnpm test", "e2e": "pnpm test:e2e"}})["verify"]]
        self.assertEqual(steps, ["test"])  # verify runs it only when `verify.order` names it

    def test_ships_one_call_may_end_with_reads(self):
        ship = os.path.join(SCRIPTS, "ship.py")
        self.assertEqual(self.call(f'python3 "{ship}" login --note "x" && git commit -q -F .sdlc/.work/commit-msg.txt '
                                   "&& git log --oneline -1 && git status --short"), {})
        self.denied(f'python3 "{ship}" login && git commit -q -F m.txt && node probe.js')

    def test_a_prefix_stays_in_front_of_the_kill(self):
        for cmd, want in (("time node p.js", "^time " + KILL + r"node p\.js$"),
                          ("A=1 B='x y' node p.js", "^A=1 B='x y' " + KILL + r"node p\.js$"),
                          ("time A=1 node p.js | tail -3", "^time A=1 " + KILL + r"node p\.js \| tail -3$"),
                          ("ls\nnode p.js", "^ls\n" + KILL + r"node p\.js$"),
                          ("python3 -c 'a\nb'", "^" + KILL + "python3 -c 'a\nb'$")):
            self.assertRegex(self.call(cmd)["updatedInput"]["command"], want, cmd)

    def test_the_plugins_scripts_are_known_through_a_variable(self):
        state, report = os.path.join(SCRIPTS, "state.py"), os.path.join(SCRIPTS, "review_report.py")
        self.assertEqual(self.call(f'S="{SCRIPTS}"; F=login\npython3 "$S/state.py" log $F x\npython3 ${{S}}/review_report.py $F'), {})
        self.assertEqual(self.call(f'python3 "{state}" log login x\npython3 "{report}" login'), {})
        # set to something else since, or never set here: an ordinary step
        self.denied(f'S="{SCRIPTS}"; S=/tmp; python3 $S/state.py; python3 $S/review_report.py')
        self.denied("python3 $S/state.py; python3 $S/review_report.py")
        self.assertRegex(self.call('X=python3; $X p.js')["updatedInput"]["command"], KILL)  # only the plugin's scripts
        self.denied(f'S="{SCRIPTS}" | python3 $S/state.py; node a.js')

    def test_no_form_hides_a_slow_step(self):
        for cmd in ("echo $'\\'' ; sleep 900 # '", 'echo "\\"" ; sleep 900 ; node "\\""', "ls\nsleep 900\nsleep 900",
                    "ls # it's\nsleep 900 # it's", "time for i in 1 2; do sleep 900; done", "A=1 for", "A=$(sleep 900) ls",
                    'echo "$(sleep 900)"', 'echo "`sleep 900`"', "cat <<E\nx\nE", "node a.js\nnode b.js",
                    "time (sleep 900)", "& sleep 900", "f() {\nsleep 900\n}\nf", "sleep 900 & ls"):
            out = self.call(cmd)
            self.assertTrue(out, cmd)
            if out.get("permissionDecision") != "deny":
                self.assertRegex(out["updatedInput"]["command"], KILL + "sleep 900", cmd)

    def test_a_quote_escaped_in_double_quotes_does_not_end_them(self):
        self.assertEqual([s for s, _ in pb.split_top_level('echo "a\\"; b" ; ls')], ['echo "a\\"; b" ', " ls"])


if __name__ == "__main__":
    unittest.main()
