"""Code-health fixes B3 (CH-2, CH-3, CH-9, CH-21): hot paths that grew with every finished feature or rule."""
import builtins
import sys
from unittest import mock

from helpers import PLUGIN_ROOT, ProjectTestCase

sys.path.insert(0, PLUGIN_ROOT)
from core import config_loader, rule_engine  # noqa: E402


class HotPathTest(ProjectTestCase):
    def test_transcript_is_read_once_per_run(self):
        transcript = self.write("t.jsonl", '{"msg": "done here"}\n')
        rules = []
        for i in range(3):
            path = self.write(f".claude/hookify.r{i}.local.md",
                              f"---\nname: r{i}\nenabled: true\nevent: stop\naction: warn\nconditions:\n"
                              f"  - field: transcript\n    operator: contains\n    pattern: nope{i}\n---\nmsg {i}\n")
            rules.append(config_loader.load_rule_file(path))
        opened = []
        real_open = builtins.open

        def counting_open(path, *a, **kw):
            if str(path) == transcript:
                opened.append(path)
            return real_open(path, *a, **kw)
        with mock.patch.object(builtins, "open", counting_open):
            rule_engine.RuleEngine().evaluate_rules([r for r in rules if r], {
                "hook_event_name": "Stop", "transcript_path": transcript})
        self.assertEqual(len(opened), 1)
