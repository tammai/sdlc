"""hooks/pretooluse.py: in a set-up project, a lesson goes into the repo, not into Claude Code's auto-memory."""
import os
import shutil
import tempfile
import unittest

from helpers import ProjectTestCase, decision

FEEDBACK = "---\nname: x\ndescription: y\nmetadata:\n  type: feedback\n---\n\nAlways run the suite.\n"
USER = "---\nname: x\ndescription: y\nmetadata:\n  type: user\n---\n\nUses vim.\n"


class MemoryGuardTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.config = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-config-"))
        self.addCleanup(shutil.rmtree, self.config, ignore_errors=True)
        self.memory = os.path.join(self.config, "projects", "-proj", "memory")
        os.makedirs(self.memory)

    def call(self, tool, name, **tool_input):
        return decision("pretooluse.py", tool, dict(file_path=os.path.join(self.memory, name), **tool_input),
                        self.root)

    def test_a_lesson_written_to_memory_is_denied_in_a_set_up_project(self):
        self.write(".sdlc/config.json", "{}")
        self.assertEqual(self.call("Write", "lesson.md", content=FEEDBACK), "deny")
        self.assertEqual(self.call("Write", "untyped.md", content="Always run the suite.\n"), "deny")

    def test_a_user_memory_and_the_index_pass(self):
        self.write(".sdlc/config.json", "{}")
        self.assertIsNone(self.call("Write", "me.md", content=USER))
        self.assertIsNone(self.call("Write", "MEMORY.md", content="- [x](x.md) - y\n"))

    def test_an_edit_is_judged_by_the_type_it_leaves(self):
        self.write(".sdlc/config.json", "{}")
        for name, text in (("me.md", USER), ("lesson.md", FEEDBACK)):
            with open(os.path.join(self.memory, name), "w", encoding="utf-8") as f:
                f.write(text)
        self.assertIsNone(self.call("Edit", "me.md", old_string="vim", new_string="emacs"))
        self.assertEqual(self.call("Edit", "lesson.md", old_string="suite", new_string="tests"), "deny")
        self.assertEqual(self.call("Edit", "me.md", old_string="type: user", new_string="type: project"), "deny")

    def test_without_sdlc_it_is_silent(self):
        self.assertIsNone(self.call("Write", "lesson.md", content=FEEDBACK))


if __name__ == "__main__":
    unittest.main()
