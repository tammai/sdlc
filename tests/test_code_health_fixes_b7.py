"""Code-health fixes B7 (CH-16, CH-17): the host hook runs an event's scripts in parallel, and a workbench's guards
lex one command once per dialect."""
import importlib.util
import os
import sys
import time
from unittest import mock

from helpers import PLUGIN_ROOT, ProjectTestCase

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "hooks"))
import role_guard  # noqa: E402

spec = importlib.util.spec_from_file_location("host_hook_b7", os.path.join(PLUGIN_ROOT, "hosts", "hook.py"))
host_hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host_hook)

# Each script leaves its marker, then waits (bounded) for the other's: it meets the other only if both run at once
MEET = ("import json, os, sys, time\nsys.stdin.read()\nme, other = sys.argv[0][:-3] + '.marker', '%s'\n"
        "open(me, 'w').close()\nend = time.monotonic() + 5\n"
        "while not os.path.exists(other) and time.monotonic() < end:\n    time.sleep(0.02)\n"
        "print(json.dumps({'systemMessage': '%s ' + ('met' if os.path.exists(other) else 'alone')}))\n")


class HostTest(ProjectTestCase):
    def test_host_hook_runs_scripts_in_parallel(self):
        # no clock: run one after the other, the first script would wait out its bound alone
        self.write("hooks/a.py", MEET % (self.path("hooks/b.marker"), "first"))
        self.write("hooks/b.py", MEET % (self.path("hooks/a.marker"), "second"))
        payload = {"hook_event_name": "Stop", "cwd": self.root}
        with mock.patch.object(host_hook, "PLUGIN_ROOT", self.root), \
                mock.patch.dict(host_hook.SCRIPTS, {"Stop": ["a.py", "b.py"]}):
            outs, complete = host_hook.run_scripts(payload, None, time.monotonic() + 20)
        self.assertTrue(complete)
        # script order, not finish order; each met the other's marker
        self.assertEqual([o["systemMessage"] for o in outs], ["first met", "second met"])

    def test_workbench_command_is_lexed_once_per_dialect(self):
        calls = []
        real = role_guard._lex

        def counting(s, i, stop, dialect, nest):
            if nest == 0 and i == 0:
                calls.append((s, dialect))
            return real(s, i, stop, dialect, nest)
        command = "cd api && echo hi > notes.txt; cat <<EOF > web/x.md\nbody\nEOF\n"
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": self.root}
        getattr(role_guard, "_lex_cached", None) and role_guard._lex_cached.cache_clear()
        with mock.patch.object(role_guard, "_lex", counting):
            for repo in ("api", "web", "docs"):  # one check per read-only repo, as read_only_problem makes
                role_guard.written(data, self.root, {role_guard.canon(repo)}, folders=True)
        self.assertGreater(len(calls), 0)
        self.assertEqual(len(calls), len(set(calls)), calls)  # each command (here-doc bodies too) once per dialect
