"""Free-drive, what an advisory repo still gets (ADR 0047): one sentence on each prompt, a commit gate on the
project's tests with a WIP way out, one review asked for on a sensitive diff, and a summary."""
import json
import os
import subprocess
import sys

from helpers import HOOKS, SCAFFOLD, ProjectTestCase, run_hook

TEST = "python3 -m unittest"


def hook(name):
    return ["python3", os.path.join(HOOKS, name)]


class FreeDriveTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.git = ["git", "-C", self.root, "-c", "user.email=t@t", "-c", "user.name=t"]
        self.write(".gitignore", ".sdlc/.work/\n")
        self.write("src/app.py", "A = 1\n")
        self.write_config(mode="advisory", commands={"test": TEST})
        subprocess.run(self.git + ["init", "-q"], check=True)
        self.commit("base")

    def commit(self, message):
        subprocess.run(self.git + ["add", "-A"], check=True)
        subprocess.run(self.git + ["commit", "-qm", message], check=True)

    def run_one(self, script, event, tool=None, **tool_input):
        payload = {"hook_event_name": event, "cwd": self.root}
        if tool:
            payload.update(tool_name=tool, tool_input=tool_input)
        else:
            payload.update(tool_input)
        code, out, raw, err = run_hook(hook(script), payload, self.root)
        self.assertEqual(code, 0, err)
        return out

    def try_commit(self, command="git commit -m change"):
        out = self.run_one("pretooluse.py", "PreToolUse", "Bash", command=command) or {}
        hso = out.get("hookSpecificOutput") or {}
        return hso.get("permissionDecisionReason") if hso.get("permissionDecision") == "deny" else None

    def tests_ran(self, passed=True, command=TEST):
        self.run_one("verify_freshness.py", "PostToolUse" if passed else "PostToolUseFailure", "Bash", command=command)

    def edit(self, path="src/app.py", text="A = 2\n"):
        self.write(path, text)
        subprocess.run(self.git + ["add", "-A"], check=True)

    def test_a_prompt_carries_the_failure_mode_sentence_and_a_task_notice_does_not(self):
        out = self.run_one("userpromptsubmit.py", "UserPromptSubmit", prompt="add a retry to the uploader")
        self.assertIn("damaged, malformed, empty or repeated", out["hookSpecificOutput"]["additionalContext"])
        out = self.run_one("userpromptsubmit.py", "UserPromptSubmit", prompt="<task-notification>done</task-notification>")
        self.assertNotIn("hookSpecificOutput", out or {})
        self.write_config(mode="full")
        out = self.run_one("userpromptsubmit.py", "UserPromptSubmit", prompt="add a retry to the uploader")
        self.assertNotIn("hookSpecificOutput", out or {})  # the flow has its own Define step

    def test_a_commit_of_code_needs_a_passing_run_of_that_code(self):
        self.edit()
        self.assertIn(TEST, self.try_commit())  # no run seen
        self.tests_ran(passed=False)
        self.assertIn("failed", self.try_commit())
        self.tests_ran()
        self.assertIsNone(self.try_commit())
        self.edit(text="A = 3\n")  # changed since the run
        self.assertIn(TEST, self.try_commit())
        self.tests_ran(command=TEST + " -k one")  # a partial run proves nothing
        self.assertIsNotNone(self.try_commit())

    def test_a_commit_that_names_its_files_is_gated_too(self):
        # 3.34.0 smoke D7: `git commit -m … -- calc.py` with nothing staged skipped the gate and the WIP count
        self.write("src/app.py", "A = 2\n")  # changed, not staged
        for command in ("git commit -m tidy -- src/app.py", "git commit src/app.py -m tidy", "git commit -m tidy"):
            self.assertIn(TEST, self.try_commit(command) or "", command)
        self.assertIsNone(self.try_commit("git commit -m 'WIP tidy' -- src/app.py"))
        out = subprocess.run(["python3", os.path.join(HOOKS, "free_drive.py"), "summary", "--root", self.root, "--json"],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out)["wip"], 1, out)

    def test_a_word_in_the_message_is_not_a_staging_command(self):
        self.write("notes.py", "B = 1\n")  # untracked: only a command that stages would carry it
        self.edit("README.md", "docs only\n")
        subprocess.run(self.git + ["reset", "-q", "notes.py"], check=True)
        self.assertIsNone(self.try_commit("git commit -m 'Document add and stage'"))
        self.assertIn(TEST, self.try_commit("git add -A && git commit -m docs") or "")

    def test_a_command_that_writes_and_commits_in_one_go_is_held(self):
        # 3.35.1 smoke D7: `printf … >> src.js && git add src.js && git commit` went through with the tests failing;
        # the gate runs before the command, so it saw no changed code
        self.tests_ran()
        held = self.try_commit("git switch -c feat/x && printf 'B = 1\\n' >> src/app.py && git add src/app.py && "
                               "git commit -m 'add B'")
        self.assertIn("its own command", held or "")
        self.assertIn("1 commit held", self.summary())
        self.assertIsNone(self.try_commit("cd . && git add -A && git commit -m docs"))  # git and cd only
        self.assertIsNone(self.try_commit("echo x >> src/app.py && git commit -am 'WIP: half'"))

    def test_what_the_gate_lets_through(self):
        self.edit("README.md", "docs only\n")
        self.assertIsNone(self.try_commit())
        self.edit()
        self.assertIsNone(self.try_commit('git commit -m "WIP: half done"'))  # the way out, logged
        self.assertIsNone(self.try_commit("git status"))
        self.write_config(mode="advisory", commands={})
        self.assertIsNone(self.try_commit())  # no test command on record: nothing to hold it to
        log = self.summary()
        self.assertIn("WIP", log)
        self.assertIn("no test command", log)

    def test_a_commit_with_no_code_file_has_its_own_count(self):
        # 3.35.1 smoke: a docs-only commit left no line, so the summary's commits didn't add up to the log's
        self.assertIsNone(self.try_commit())  # nothing changed: nothing to count
        self.assertIn("0 commits with no code file", self.summary())
        self.edit("README.md", "docs only\n")
        self.assertIsNone(self.try_commit())
        out = self.summary()
        self.assertIn("1 commit with no code file", out)
        self.assertIn("Commits: 0 let through", out)

    def test_a_full_repo_gets_none_of_it(self):
        self.write_config(mode="full")
        self.edit()
        self.assertIsNone(self.try_commit())

    def test_a_sensitive_diff_asks_for_one_review_once(self):
        self.edit("src/auth/login.py", "def login():\n    return True\n")
        self.tests_ran()
        reason = self.try_commit()
        self.assertIn("src/auth/login.py", reason)
        self.assertIn("sdlc:security-reviewer", reason)
        self.run_one("model_router.py", "PreToolUse", "Agent", subagent_type="sdlc:security-reviewer", prompt="review")
        self.assertIsNone(self.try_commit())
        self.edit("src/auth/login.py", "def login():\n    return False\n")  # the fix after it: one round, no loop
        self.tests_ran()
        self.assertIsNone(self.try_commit())
        self.commit("auth")
        self.edit("src/auth/login.py", "def login():\n    return None\n")  # a new commit's sensitive diff asks again
        self.tests_ran()
        self.assertIsNotNone(self.try_commit())

    def test_code_that_adds_a_query_asks_for_one_review_wherever_it_lives(self):
        self.edit("src/orders.py", 'def find(n):\n    return db.execute("SELECT id FROM orders WHERE n = " + n)\n')
        self.tests_ran()
        reason = self.try_commit()
        self.assertIn("adds query (src/orders.py:2)", reason)
        self.run_one("model_router.py", "PreToolUse", "Agent", subagent_type="sdlc:security-reviewer", prompt="review")
        self.assertIsNone(self.try_commit())

    def summary(self):
        p = subprocess.run([sys.executable, os.path.join(HOOKS, "free_drive.py"), "summary", "--root", self.root],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def test_the_summary_says_what_the_gates_did(self):
        self.edit()
        self.try_commit()
        self.tests_ran()
        self.try_commit()
        out = self.summary()
        self.assertIn("1 commit held", out)
        self.assertIn("1 passed", out)
        json.loads(subprocess.run([sys.executable, os.path.join(HOOKS, "free_drive.py"), "summary", "--root",
                                   self.root, "--json"], capture_output=True, encoding="utf-8").stdout)

    def test_free_drive_is_another_name_for_advisory_mode(self):
        self.write_config(mode="full")
        p = subprocess.run([sys.executable, SCAFFOLD, "--root", self.root, "mode", "free-drive"], capture_output=True,
                           encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with open(self.path(".sdlc/config.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["mode"], "advisory")
