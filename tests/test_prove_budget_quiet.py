"""hooks/prove_budget.py in Review: a command it doesn't change goes through untouched (no updatedInput, which auto
mode treats as a new command to review again), the plugin's bookkeeping scripts and short reads chain freely, and a
step already bounded isn't bounded twice. A slow step (the suite, an ad-hoc script) is still killed at the budget."""
import json
import os
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook
from test_prove_budget import NEEDS_TIMEOUT, STATE

HOOK = ["python3", os.path.join(HOOKS, "prove_budget.py")]
SCRIPTS = os.path.join(PLUGIN_ROOT, "scripts")


class QuietBudgetTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}}))

    def call(self, command):
        self.write(".sdlc/login/state.md", STATE.format(stage=3))
        payload = {"hook_event_name": "PreToolUse", "cwd": self.root, "tool_name": "Bash",
                   "tool_input": {"command": command, "description": "x"}}
        code, out, raw, err = run_hook(HOOK, payload, self.root)
        self.assertEqual(code, 0, err)
        return (out or {}).get("hookSpecificOutput", {})

    @NEEDS_TIMEOUT
    def test_a_command_left_as_it_is_gets_no_output(self):
        for cmd in ("head -5 a.md", "git status --short; wc -l a.md", "tail -5 x.md && ls docs"):
            self.assertEqual(self.call(cmd), {}, cmd)

    @NEEDS_TIMEOUT
    def test_rg_is_a_quick_read_unless_it_runs_a_command(self):
        # 3.35.2 smoke: Claude Code's `rg` is a shell function, so `timeout … rg` exited 127 for a reviewer
        self.assertEqual(self.call("rg -n -i 'test.lock' skills scripts; git status --short"), {})
        self.assertIn("timeout", json.dumps(self.call("rg --pre ./run.sh x .")))  # --pre runs a program per file

    @NEEDS_TIMEOUT
    def test_the_plugins_bookkeeping_scripts_chain_untimed(self):
        state, report, stats = (os.path.join(SCRIPTS, n) for n in ("state.py", "review_report.py", "diff_stats.py"))
        cmd = (f'python3 "{state}" advance login 3 --gate pass --verified && '
               f'python3 "{stats}" --format md --base abc --plan .sdlc/login/state.md')
        self.assertEqual(self.call(cmd), {})
        cmd = f'python3 "{state}" log login "review: ran code" && python3 "{report}" login --agent code-reviewer --round 1 --findings f.json'
        self.assertEqual(self.call(cmd), {})
        # a lookalike outside the plugin is an ordinary slow step
        self.assertRegex(self.call("python3 scripts/state.py log x y")["updatedInput"]["command"], r"timeout -k 5 120 ")

    @NEEDS_TIMEOUT
    def test_grep_and_sed_line_ranges_are_quick_reads(self):
        self.assertEqual(self.call("grep -n foo a.md; grep -rn bar docs; sed -n 10,20p a.md; sed -n '5p' b.md"), {})
        # sed that can write or run commands is not a read
        for cmd in ("sed -i s/a/b/ a.md", "sed -n 'w out' a.md", "sed -n 1e a.md"):
            self.assertIn("timeout -k 5 120 ", self.call(cmd)["updatedInput"]["command"], cmd)

    @NEEDS_TIMEOUT
    def test_a_step_already_bounded_is_not_wrapped_again(self):
        self.assertEqual(self.call("timeout -k 5 120 python3 x.py"), {})
        self.assertEqual(self.call("timeout -k 5 60 node probe.js | tail -3"), {})
        # a longer bound than the budget is not a bound
        self.assertRegex(self.call("timeout -k 5 900 node probe.js")["updatedInput"]["command"],
                         r"^g?timeout -k 5 120 timeout -k 5 900 node probe\.js$")
        # two bounded steps still add up past the budget
        self.assertEqual(self.call("timeout -k 5 120 node a.js && timeout -k 5 120 node b.js")["permissionDecision"],
                         "deny")

    @NEEDS_TIMEOUT
    def test_a_slow_step_is_still_killed_at_the_budget(self):
        self.assertRegex(self.call("node probe.js")["updatedInput"]["command"], r"^g?timeout -k 5 120 node probe\.js$")
        self.assertEqual(self.call("node a.js && node b.js")["permissionDecision"], "deny")


if __name__ == "__main__":
    unittest.main()
