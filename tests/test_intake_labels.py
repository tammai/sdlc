"""`intake.py collect` reads `priority:`, `size:` and `type:` labels into each issue candidate."""
import json
import os
import unittest

from helpers import PLUGIN_ROOT
from test_closed_loop_intake import IntakeCase


def issue(number, *labels):
    return {"number": number, "title": f"Issue {number}", "body": "", "url": f"https://github.com/o/r/issues/{number}",
            "labels": [{"name": name} for name in labels]}


class LabelsTest(IntakeCase):
    def collect(self, *issues):
        self.write("issues.json", json.dumps(list(issues)))
        code, out = self.intake("collect")
        self.assertEqual(code, 0, out)
        return {c["key"]: c for c in out["candidates"]}, out["errors"]

    def fields(self, candidate):
        return {k: candidate[k] for k in ("priority", "size", "type") if k in candidate}

    def test_labels_fill_priority_size_and_type(self):
        found, errors = self.collect(issue(1, "priority:high", "size:M", "type:bug"),
                                     issue(2, "Priority: NORMAL", "SIZE : s", "Type:Feature"),
                                     issue(3, "priority:low", "size:L", "type:docs-site"))
        self.assertEqual(errors, [])
        self.assertEqual(self.fields(found["gh-1"]), {"priority": "high", "size": "M", "type": "bug"})
        self.assertEqual(self.fields(found["gh-2"]), {"priority": "normal", "size": "S", "type": "feature"})
        self.assertEqual(self.fields(found["gh-3"]), {"priority": "low", "size": "L", "type": "docs-site"})

    def test_no_label_no_key(self):
        self.write(".sdlc/todo.md", "# Todo\n\n## Open\n- [ ] priority:high size:M type:bug\n")
        found, errors = self.collect(issue(4), issue(5, "bug", "priority", "sizeM", "typebug"),
                                     {"number": 6, "title": "Odd labels", "labels": [None, "size:M", {"name": None}, {}]},
                                     issue(17, "priority:high"))
        self.assertEqual(errors, [])
        self.assertEqual(self.fields(found.pop("gh-17")), {"priority": "high"})  # a labelled issue beside them
        for key, c in found.items():
            self.assertEqual(self.fields(c), {}, key)
        self.assertTrue(any(k.startswith("todo:") for k in found))

    def test_disagreeing_labels_drop_the_key_with_an_error(self):
        found, errors = self.collect(issue(7, "size:S", "size:L", "priority:high", "type:bug"),
                                     issue(8, "size:M", "Size:m", "type:bug", "TYPE:Bug"))
        self.assertEqual(self.fields(found["gh-7"]), {"priority": "high", "type": "bug"})
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("#7", errors[0])
        self.assertIn("size:S", errors[0])
        self.assertIn("size:L", errors[0])
        self.assertEqual(self.fields(found["gh-8"]), {"size": "M", "type": "bug"})

    def test_a_strange_value_drops_the_key_with_an_error(self):
        found, errors = self.collect(issue(9, "size:XL", "priority:high"),
                                     issue(10, "priority:urgent", "size:S", "type:bug"),
                                     issue(11, "type:", "size:L"),
                                     issue(12, "type:good first issue", "priority:low"),
                                     issue(13, "type:$(touch pwned)", "size:M"))
        self.assertEqual(self.fields(found["gh-9"]), {"priority": "high"})
        self.assertEqual(self.fields(found["gh-10"]), {"size": "S", "type": "bug"})
        self.assertEqual(self.fields(found["gh-11"]), {"size": "L"})
        self.assertEqual(self.fields(found["gh-12"]), {"priority": "low"})
        self.assertEqual(self.fields(found["gh-13"]), {"size": "M"})
        self.assertEqual(len(errors), 5, errors)
        for number, label in ((9, "size:XL"), (10, "priority:urgent"), (11, "type:"),
                              (12, "type:good first issue"), (13, "type:$(touch pwned)")):
            self.assertTrue(any(f"#{number}:" in e and label in e for e in errors), (number, errors))
        self.assertFalse(os.path.exists(self.path("pwned")))

    def test_the_label_filter_is_unchanged(self):
        self.write(".sdlc/config.json", json.dumps({"intake": {"labels": ["bug"]}}))
        found, errors = self.collect(issue(14, "bug", "priority:high", "size:S"), issue(15, "idea", "priority:low"),
                                     issue(16, "type:bug"))
        self.assertEqual(errors, [])
        self.assertEqual(sorted(k for k in found if k.startswith("gh-")), ["gh-14"])  # `type:bug` isn't the label `bug`
        self.assertEqual(self.fields(found["gh-14"]), {"priority": "high", "size": "S"})


class IntakeCommandTest(unittest.TestCase):
    def test_the_intake_command_uses_the_candidates_values(self):
        with open(os.path.join(PLUGIN_ROOT, "commands", "intake.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("the candidate's `size`", text)
        self.assertIn("the candidate's `priority`", text)
        self.assertIn("`type`", text)
        self.assertIn("into the reason", text)


if __name__ == "__main__":
    unittest.main()
