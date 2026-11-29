"""Code-health round 2, B5 (CH-7, CH-12, todo): per call or per run, the work the report names runs once; the
code-health leftovers (no stat outside the repo, report names with a time, grouped links, a smaller duplicate index)."""
import io
import os
import re
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase

sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import code_health  # noqa: E402
import diff_stats  # noqa: E402
import prune  # noqa: E402
import read_only_watch  # noqa: E402
import sdlc_layout  # noqa: E402
import sdlc_review_gate  # noqa: E402
import sdlc_scopes  # noqa: E402
import verify  # noqa: E402
import verify_freshness as vf  # noqa: E402

STATE = "# {name}\nStatus: {status}\nProcess: 3\nRisk: low\nBase: {base}\nCurrent: Stage 4 – Ship\n"


def counting(target, name, calls, match=lambda *a, **k: True):
    real = getattr(target, name)

    def wrapper(*args, **kwargs):
        if match(*args, **kwargs):
            calls.append(args)
        return real(*args, **kwargs)
    return mock.patch.object(target, name, wrapper)


class SpeedTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.write("a.ts", "one\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        self.base = self.git("rev-parse", "HEAD")

    def test_repeated_work_runs_once(self):
        for n in range(3):
            self.write(f"src/f{n}.ts", f"export function name{n}() {{ return {n} }}\n")
        calls = []
        with counting(sdlc_layout, "docs_dir", calls):
            self.assertEqual(len(vf.changed_since(self.root, self.base)), 3)
        self.assertEqual(len(calls), 1, "freshness reads the config once per check")

        calls = []
        with counting(diff_stats, "git", calls, lambda root, *args, **k: args[:1] == ("grep",)):
            facts = diff_stats.collect(self.root, self.base)
        self.assertEqual(sorted(e["name"] for e in facts["exports"]), ["name0", "name1", "name2"])
        self.assertEqual(len(calls), 1, "one grep for all new names")

        self.git("checkout", "-q", "-b", "feature")
        self.write(".sdlc/login/state.md", STATE.format(name="login", status="active", base=self.base))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "work")
        sha = self.git("rev-parse", "HEAD")
        calls = []
        with counting(sdlc_review_gate, "_git", calls, lambda root, *args: args[:1] == ("diff-tree",)):
            sdlc_review_gate.decide(self.root, [sha[:7]], set())
        self.assertLessEqual(len(calls), 1, "the gate runs one diff-tree per commit")

        calls = []
        with counting(read_only_watch, "git", calls, lambda repo, *args: args[:1] == ("rev-parse",)):
            import gitq
            with counting(gitq, "run", calls, lambda repo, *args, **k: args[:1] == ("rev-parse",)):
                snap = read_only_watch.snapshot(self.root)
        self.assertEqual(snap["refs"]["HEAD"], sha)
        self.assertEqual(len(calls), 1, "the watch reads HEAD once")

        calls = []
        with mock.patch.object(sdlc_scopes, "is_workbench", return_value=True), \
                counting(sdlc_scopes, "branched_repos", calls):
            for _ in range(3):
                verify._branched(self.root, "login")
        self.assertEqual(len(calls), 1, "verify resolves branched repos once")

        for name in ("one", "two", "three"):
            self.write(f".sdlc/{name}/state.md", STATE.format(name=name, status="done", base=self.base))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "done")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "feature")
        calls = []
        with counting(sdlc_layout, "features", calls), redirect_stdout(io.TextIOWrapper(io.BytesIO())):
            prune.main(["--root", self.root, "list", "--older-than", "0"])
        self.assertEqual(len(calls), 1, "prune lists features once")

    def test_code_health_leftovers(self):
        outside = self.path("../b5-outside-" + os.path.basename(self.root))
        os.makedirs(os.path.join(outside, "x"), exist_ok=True)
        self.addCleanup(lambda: __import__("shutil").rmtree(outside, ignore_errors=True))
        os.symlink(outside, self.path("out"))
        text = "See `out/x/y.md` and `nothere/../../b5/x.md` and [a](../x/../y.md).\n"
        self.write("knowledge/a.md", text)
        root = os.path.realpath(self.root)
        seen = []
        for name in ("isdir", "lexists", "exists", "isfile", "islink"):
            real = getattr(os.path, name)

            def spy(p, _real=real):
                seen.append(os.path.abspath(p))
                return _real(p)
            mock.patch.object(os.path, name, spy).start()
        try:
            code_health.stale_refs(self.root, {"knowledge/a.md": text}, ["knowledge/a.md"], False)
        finally:
            mock.patch.stopall()
        here = (root, os.path.abspath(self.root))
        outside_seen = [p for p in seen if not any((p + os.sep).startswith(r + os.sep) for r in here)
                        and not any((r + os.sep).startswith(p + os.sep) for r in here)]  # the repo's own parents: fine
        self.assertEqual(outside_seen, [], "a stale-reference check never stats a folder outside the repo")
        self.assertRegex(code_health.writes(self.root)["report"], r"/\d{4}-\d{2}-\d{2}-\d{6}\.md$")
        order = ["2026-11-29-101500-2.md", "2026-11-28-235959.md", "2026-11-29-2.md", "2026-11-29.md",
                 "2026-11-29-101500.md"]  # by name, never mtime: a checkout gives every file one (review r1 L5)
        self.assertEqual(sorted(order, key=code_health.report_order),
                         ["2026-11-28-235959.md", "2026-11-29.md", "2026-11-29-2.md", "2026-11-29-101500.md",
                          "2026-11-29-101500-2.md"])
        self.assertEqual(sorted(["2026-11-29-101500.md", "2026-11-29-notes.md"], key=code_health.report_order)[-1],
                         "2026-11-29-101500.md")  # a hand-named file is never "last" (round-2 review N8)
        few = [f"a/l{i}" for i in range(5)]
        self.assertEqual(code_health.agent_links(few), few)
        many = [f"a/l{i}" for i in range(150)] + [f"b/c/m{i}" for i in range(100)] + ["top"]
        grouped = code_health.agent_links(many)
        self.assertEqual(len(grouped), 3)
        self.assertEqual(grouped[0], "top")  # a lone link stays its path; the repo's top folder sorts first
        self.assertTrue(grouped[1].startswith("a/{l0,") and grouped[2].startswith("b/c/{m0,"), grouped)
        block = "\n".join(f"line {i} = value" for i in range(8))
        texts = {"x.py": block + "\nunique_x()\n", "y.py": "other()\n" + block}
        leads, more = code_health.duplicates(texts)
        self.assertEqual([[p["file"] for p in d["places"]] for d in leads], [["x.py", "y.py"]])
        src = open(os.path.join(PLUGIN_ROOT, "scripts", "code_health.py"), encoding="utf-8").read()
        dup = re.search(r"^def duplicates\(.*?(?=^def )", src, re.M | re.S).group(0)
        self.assertIn("seen[h] <= MAX_PLACES", dup)  # positions kept only for windows seen more than once


if __name__ == "__main__":
    unittest.main()
