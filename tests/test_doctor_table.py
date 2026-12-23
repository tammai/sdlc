"""hooks/doctor_table.py: a turn that ran `doctor.py --format md` ends with its table in the reply (smoke tests 3.26.1
and 3.31.7 B2: on Sonnet the reply said "results as in the table above", and the user never sees a command's output)."""
import json
import os
import sys
import threading
import time
import unittest

from helpers import HOOKS, ProjectTestCase, run_hook

HOOK = [sys.executable, os.path.join(HOOKS, "doctor_table.py")]
TABLE = ("| | Check | Detail | Fix |\n|---|---|---|---|\n| ✅ | environment · git | /usr/bin/git |  |\n"
         "| ⚠️ | repo · setup | not set up for sdlc | /sdlc:setup |\n\n**0 failing, 1 warning, 1 ok.**\n")


class DoctorTableTest(ProjectTestCase):
    def transcript(self, reply, command='python3 "/x/scripts/doctor.py" --format md', earlier=None):
        """A session: an earlier turn (optional), then the user's prompt, the doctor call, its result and the reply."""
        lines = []
        if earlier:
            lines += earlier
        lines += [
            {"type": "user", "message": {"role": "user", "content": "/sdlc:doctor"}},
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "toolu_d", "name": "Bash", "input": {"command": command}}]}},
            {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "toolu_d", "content": TABLE}]}},
            {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": reply}]}},
        ]
        return self.write("t.jsonl", "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines))

    def stop(self, path, **extra):
        payload = {"hook_event_name": "Stop", "cwd": self.root, "transcript_path": path, "stop_hook_active": False}
        payload.update(extra)
        return run_hook(HOOK, payload, self.root, {"PYTHONUTF8": "1"})

    def test_a_summary_instead_of_the_table_is_sent_back_once(self):
        code, out, raw, _ = self.stop(self.transcript("Done, results as in the table above. No failures."))
        self.assertEqual(code, 0)
        self.assertEqual(out["decision"], "block", raw)
        self.assertIn("table", out["reason"])
        # the turn it sent back ends whatever the reply: once, never a loop
        self.assertEqual(self.stop(self.transcript("Still a summary."), stop_hook_active=True)[2], "")

    def test_the_table_copied_into_the_reply_ends_the_turn(self):
        self.assertEqual(self.stop(self.transcript(TABLE + "\nNo failures; run /sdlc:setup when you're ready."))[2], "")

    def test_a_reply_not_yet_in_the_transcript_is_waited_for(self):
        # 3.35.1 smoke B2: the hook read the transcript 70 ms before the reply's entry was written, and sent back a
        # reply that already held the whole table
        path = self.transcript("x")
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines(keepends=True)
        reply = json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "text", "text": TABLE + "\nNo failures."}]}}, ensure_ascii=False) + "\n"
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.writelines(lines[:-1])

        def late():
            with open(path, "a", encoding="utf-8", newline="\n") as f:
                f.write(reply)
        timer = threading.Timer(0.8, late)
        timer.start()
        try:
            self.assertEqual(self.stop(path)[2], "")
        finally:
            timer.join()
        # run again with the 3 s wait (3.35.1 rerun): the entry still wasn't there, but Stop's own input carries the
        # reply as `last_assistant_message`, so the hook reads that and doesn't wait at all
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.writelines(lines[:-1])
        began = time.time()
        self.assertEqual(self.stop(path, last_assistant_message=TABLE + "\nNo failures.")[2], "")
        self.assertLess(time.time() - began, 2.5)
        self.assertEqual(self.stop(path, last_assistant_message="Results as in the table above.")[1]["decision"],
                         "block")
        # a reply that never arrives is still sent back, after the wait
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.writelines(lines[:-1])
        self.assertEqual(self.stop(path)[1]["decision"], "block")

    def test_a_turn_without_doctor_or_without_md_is_left_alone(self):
        self.assertEqual(self.stop(self.transcript("ok", command="git status"))[2], "")
        self.assertEqual(self.stop(self.transcript("ok", command='python3 "/x/scripts/doctor.py"'))[2], "")  # JSON
        # doctor ran in an earlier turn: this turn's reply owes nothing
        earlier = [
            {"type": "user", "message": {"role": "user", "content": "/sdlc:doctor"}},
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "toolu_e", "name": "Bash",
                 "input": {"command": 'python3 "/x/scripts/doctor.py" --format md'}}]}},
            {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "toolu_e", "content": TABLE}]}},
            {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": TABLE}]}},
            {"type": "user", "message": {"role": "user", "content": "thanks, now fix the gitignore"}},
            {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "Done."}]}},
        ]
        self.write("t2.jsonl", "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in earlier))
        self.assertEqual(self.stop(self.path("t2.jsonl"))[2], "")

    def test_hooks_json_runs_it_at_stop(self):
        with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as f:
            stop = json.load(f)["hooks"]["Stop"]
        self.assertTrue(any("hooks/doctor_table.py" in h["command"] for m in stop for h in m["hooks"]))

    def test_a_missing_or_broken_transcript_says_nothing(self):
        self.assertEqual(self.stop(self.path("nope.jsonl"))[2], "")
        self.write("bad.jsonl", "{not json\n")
        self.assertEqual(self.stop(self.path("bad.jsonl"))[2], "")


if __name__ == "__main__":
    unittest.main()
