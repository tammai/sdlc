"""Work this session did not write isn't thrown away without a question (ADR 0049): `rm -r` of a folder,
`git reset --hard`, `git clean -f`, and a force push with no branch named while on main."""
import json
import os
import subprocess
import time

from helpers import HOOKS, ProjectTestCase, rmtree, run_hook

HOUR = 3600


class WorkLossCase(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.git = ["git", "-C", self.root, "-c", "user.email=t@t", "-c", "user.name=t"]
        self.write("src/app.py", "print(1)\n")
        self.write(".gitignore", "dist/\n.session.jsonl\n")
        subprocess.run(self.git + ["init", "-q", "-b", "main"], check=True)
        subprocess.run(self.git + ["add", "-A"], check=True)
        subprocess.run(self.git + ["commit", "-qm", "base"], check=True)
        self.started = time.time() - HOUR
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(self.started)) + ".000Z"
        self.write(".session.jsonl", json.dumps({"type": "mode"}) + "\n"
                   + json.dumps({"type": "user", "timestamp": stamp}) + "\n")

    def old(self, rel, text="x\n"):
        """A file last written before the session started."""
        self.write(rel, text)
        os.utime(self.path(rel), (self.started - HOUR, self.started - HOUR))

    def pre(self, command, cwd=None, transcript=True):
        data = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command},
                "cwd": cwd or self.root}
        if transcript:
            data["transcript_path"] = self.path(".session.jsonl")
        code, out, raw, err = run_hook(["python3", os.path.join(HOOKS, "pretooluse.py")], data, self.root)
        self.assertEqual(code, 0, err)
        self.assertIsNotNone(out, raw)
        return (out.get("hookSpecificOutput") or {}).get("permissionDecision"), json.dumps(out)


class RemovingAFolderTest(WorkLossCase):
    def test_a_folder_with_work_from_before_the_session_asks(self):
        self.old("notes/plan.md")  # never committed, not ignored: git can't give it back
        decision, out = self.pre("rm -rf notes")
        self.assertEqual(decision, "ask", out)
        self.assertIn("notes/plan.md", out)
        self.old("src/app.py", "print(2)\n")  # a tracked file edited before the session
        self.assertEqual(self.pre("cd . && rm -rf ./src")[0], "ask")

    def test_what_git_or_a_build_gives_back_passes(self):
        self.old("dist/out.js")  # ignored: a build output
        self.write("scratch/a.txt", "made now\n")  # written in this session
        os.utime(self.path("src/app.py"), (self.started - HOUR, self.started - HOUR))  # committed, unchanged
        for command in ("rm -rf dist", "rm -rf scratch", "rm -rf src", "rm -rf missing", "rm -rf $OUT/x",
                        "rm notes.txt", "echo 'rm -rf notes'"):
            self.assertIsNone(self.pre(command)[0], command)

    def test_a_whole_repo_from_before_the_session_asks(self):
        import tempfile
        home = tempfile.mkdtemp(dir=os.path.expanduser("~"), prefix=".sdlc-test-")
        self.addCleanup(lambda: rmtree(home))
        sub = os.path.join(home, "lib")
        os.makedirs(sub)
        subprocess.run(["git", "-C", sub, "init", "-q"], check=True)
        config = os.path.join(sub, ".git", "config")
        self.assertIsNone(self.pre(f"rm -rf {sub}")[0])  # cloned in this session
        os.utime(config, (self.started - HOUR, self.started - HOUR))
        self.assertEqual(self.pre(f"rm -rf {sub}")[0], "ask")
        # 3.35.1 smoke: a reviewer's scratch copy under the temp folder, its times kept by the copy, asked a
        # guided user; a temp folder is disposable here as it is without git
        sub = self.path("vendor/lib")
        os.makedirs(sub)
        subprocess.run(["git", "-C", sub, "init", "-q"], check=True)
        config = os.path.join(sub, ".git", "config")
        os.utime(config, (self.started - HOUR, self.started - HOUR))
        self.assertIsNone(self.pre("rm -rf vendor/lib")[0])

    def test_outside_git_an_old_folder_asks_and_a_temp_one_passes(self):
        import tempfile
        home = tempfile.mkdtemp(dir=os.path.expanduser("~"), prefix=".sdlc-test-")
        self.addCleanup(lambda: __import__("shutil").rmtree(home, ignore_errors=True))
        with open(os.path.join(home, "a.txt"), "w", encoding="utf-8") as f:
            f.write("x\n")
        self.assertIsNone(self.pre(f"rm -rf {home}")[0])
        os.utime(os.path.join(home, "a.txt"), (self.started - HOUR, self.started - HOUR))
        self.assertEqual(self.pre(f"rm -rf {home}")[0], "ask")
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
        with open(os.path.join(tmp, "a.txt"), "w", encoding="utf-8") as f:
            f.write("x\n")
        os.utime(os.path.join(tmp, "a.txt"), (self.started - HOUR, self.started - HOUR))
        self.assertIsNone(self.pre(f"rm -rf {tmp}")[0])

    def test_without_a_session_start_nothing_is_asked(self):
        self.old("notes/plan.md")
        self.assertIsNone(self.pre("rm -rf notes", transcript=False)[0])

    def test_it_holds_in_advisory_mode_and_a_block_still_wins(self):
        self.write_config(mode="advisory")
        self.old("notes/plan.md")
        self.assertEqual(self.pre("rm -rf notes")[0], "ask")
        self.assertEqual(self.pre("rm -rf notes && rm -rf /")[0], "deny")


class DiscardingChangesTest(WorkLossCase):
    def test_reset_hard_asks_when_older_edits_would_go(self):
        self.assertIsNone(self.pre("git reset --hard")[0])  # nothing uncommitted
        self.write("src/app.py", "print(3)\n")  # this session's own edit
        self.assertIsNone(self.pre("git reset --hard HEAD")[0])
        self.old("src/app.py", "print(2)\n")
        for command in ("git reset --hard", "git -C . reset -q --hard HEAD~1", "git checkout -- .", "git restore ."):
            decision, out = self.pre(command)
            self.assertEqual(decision, "ask", command)
            self.assertIn("src/app.py", out)
        self.assertIsNone(self.pre("git reset --soft HEAD~1")[0])
        self.assertIsNone(self.pre("git commit -m 'undo the reset --hard'")[0])

    def test_clean_asks_when_older_untracked_files_would_go(self):
        self.write("new.txt", "now\n")
        self.assertIsNone(self.pre("git clean -fd")[0])
        self.old("notes/plan.md")
        self.assertEqual(self.pre("git clean -fd")[0], "ask")
        self.assertIsNone(self.pre("git clean -nd")[0])  # a dry run removes nothing
        self.assertIsNone(self.pre("git reset --hard")[0])  # reset leaves untracked files alone


class BareForcePushTest(WorkLossCase):
    def test_a_force_push_with_no_branch_named_is_refused_on_main(self):
        for command in ("git push --force", "git push -f origin", "git push --force-with-lease origin HEAD"):
            self.assertEqual(self.pre(command)[0], "deny", command)
        self.assertIsNone(self.pre("git push")[0])
        self.assertIsNone(self.pre("git push --force origin feature")[0])
        subprocess.run(self.git + ["switch", "-qc", "feature"], check=True)
        self.assertIsNone(self.pre("git push --force")[0])


class SlowGitTest(WorkLossCase):
    def test_a_git_that_does_not_answer_in_time_asks(self):
        import sys
        sys.path.insert(0, HOOKS)
        self.addCleanup(sys.path.remove, HOOKS)
        import work_loss

        def late(*a, **k):
            raise subprocess.TimeoutExpired("git", 1)
        real = work_loss.subprocess.run
        work_loss.subprocess.run = late
        self.addCleanup(setattr, work_loss.subprocess, "run", real)
        data = {"tool_name": "Bash", "tool_input": {"command": "git reset --hard"}, "cwd": self.root,
                "transcript_path": self.path(".session.jsonl")}
        self.assertEqual(work_loss.problem(data)[0], "ask")
        data["tool_input"] = {"command": "git status"}
        self.assertIsNone(work_loss.problem(data))
