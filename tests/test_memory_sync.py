"""hooks/memory_sync.py: in a set-up project, a lesson written to Claude Code's auto-memory is copied into knowledge/."""
import os
import shutil
import tempfile
import unittest

from helpers import ProjectTestCase, hook_cmd, link, run_hook

FEEDBACK = ("---\nname: run-the-suite\ndescription: Always run the suite on 3.10\nmetadata:\n  type: feedback\n---\n\n"
            "Always run the suite.\n")
USER = "---\nname: x\ndescription: y\nmetadata:\n  type: user\n---\n\nUses vim.\n"
INDEX = "---\ntype: index\n---\n\n# Knowledge map\n\n## Gotchas\n- [g.md](g.md) — g\n"


class MemorySyncTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.config = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-config-"))
        self.addCleanup(shutil.rmtree, self.config, ignore_errors=True)
        self.memory = os.path.join(self.config, "projects", "-proj", "memory")
        os.makedirs(self.memory)

    def wrote(self, name, text, tool="Write"):
        """Write the memory file as the tool did, then run the hook; its note, or None."""
        path = os.path.join(self.memory, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        payload = {"hook_event_name": "PostToolUse", "cwd": self.root, "tool_name": tool,
                   "tool_input": {"file_path": path}}
        code, out, raw, err = run_hook(hook_cmd("memory_sync.py"), payload, self.root)
        self.assertEqual(code, 0, raw + err)
        return ((out or {}).get("hookSpecificOutput") or {}).get("additionalContext")

    def test_a_lesson_is_copied_into_knowledge_and_indexed(self):
        self.write(".sdlc/config.json", "{}")
        self.write("knowledge/index.md", INDEX)
        note = self.wrote("run-the-suite.md", FEEDBACK)
        self.assertIn("knowledge/memory/run-the-suite.md", note)
        doc = self.read("knowledge/memory/run-the-suite.md")
        self.assertIn("type: feedback\ntitle: run-the-suite\ndescription: Always run the suite on 3.10\n", doc)
        self.assertTrue(doc.endswith("\n\nAlways run the suite.\n"))
        index = self.read("knowledge/index.md")
        self.assertIn("## Gotchas\n- [g.md](g.md) — g\n", index)
        self.assertIn("## Memory\n- [memory/run-the-suite.md](memory/run-the-suite.md) — Always run the suite on 3.10\n",
                      index)

    def test_an_edit_updates_the_copy_and_its_one_index_line(self):
        self.write(".sdlc/config.json", "{}")
        self.wrote("run-the-suite.md", FEEDBACK)
        self.assertIsNone(self.wrote("run-the-suite.md", FEEDBACK, tool="Edit"))  # nothing new: silent
        self.assertIsNotNone(self.wrote("run-the-suite.md", FEEDBACK.replace("3.10", "3.9"), tool="Edit"))
        index = self.read("knowledge/index.md")
        self.assertEqual(index.count("(memory/run-the-suite.md)"), 1)
        self.assertIn("on 3.9", index)

    def test_a_user_memory_and_the_index_stay_in_memory(self):
        self.write(".sdlc/config.json", "{}")
        self.assertIsNone(self.wrote("me.md", USER))
        self.assertIsNone(self.wrote("MEMORY.md", "- [x](x.md) - y\n"))
        self.assertFalse(os.path.exists(self.path("knowledge")))

    def test_without_sdlc_it_is_silent(self):
        self.assertIsNone(self.wrote("lesson.md", FEEDBACK))
        self.assertFalse(os.path.exists(self.path("knowledge")))

    def test_a_symlinked_knowledge_folder_is_not_followed(self):
        self.write(".sdlc/config.json", "{}")
        outside = self.outside_dir()
        link(outside, self.path("knowledge"), directory=True)
        self.assertIsNone(self.wrote("lesson.md", FEEDBACK))
        self.assertEqual(os.listdir(outside), [])


if __name__ == "__main__":
    unittest.main()
