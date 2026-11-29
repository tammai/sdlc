"""scripts/code_health.py and /sdlc:code-health: the facts a whole-codebase audit starts from (lanes, cost, agent plan,
duplicate and stale-reference leads, the ignore file, the last report), and the command and agent text."""
import json
import os
import subprocess
import sys

from helpers import PLUGIN_ROOT, ProjectTestCase

SCRIPT = os.path.join(PLUGIN_ROOT, "scripts", "code_health.py")
BLOCK = "".join(f"total_{i} = compute(order_{i}, rate={i})\n" for i in range(8))


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


class CodeHealthScanTest(ProjectTestCase):
    def scan(self, *args, code=0):
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root, "--format", "json", *args],
                           capture_output=True, encoding="utf-8", errors="replace", cwd=self.root)
        self.assertNotIn("Traceback", p.stderr + p.stdout)
        self.assertEqual(p.returncode, code, p.stderr + p.stdout)
        return json.loads(p.stdout) if code == 0 else p.stdout + p.stderr

    def git(self):
        for cmd in (["init", "-q"], ["add", "-A"]):
            subprocess.run(["git", "-C", self.root, *cmd], check=True, capture_output=True)

    def lane_files(self, out, lane):
        return set(out["lanes"][lane]["files"])

    def test_files_sorted_into_lanes_with_sizes(self):
        self.write("src/orders.py", "def total(o):\n    return sum(o)\n")
        self.write("tests/test_orders.py", "def test_total():\n    assert True\n")
        self.write("web/cart.test.ts", "it('adds', () => {})\n")
        self.write(".github/workflows/ci.yml", "on: push\njobs: {}\n")
        self.write("package.json", '{"scripts": {"test": "jest"}}\n')
        self.write("pyproject.toml", "[tool.ruff]\nline-length = 100\n")
        self.write("CLAUDE.md", "# Repo\n")
        self.write(".claude/rules/api.md", "---\npaths: src/**\n---\n")
        self.write("knowledge/index.md", "# Knowledge\n")
        self.write(".sdlc/todo.md", "# Todo\n")
        self.write("logo.png", "png")
        self.git()
        out = self.scan()
        self.assertEqual(self.lane_files(out, "code"), {"src/orders.py"})
        self.assertEqual(self.lane_files(out, "tests"), {"tests/test_orders.py", "web/cart.test.ts"})
        self.assertEqual(self.lane_files(out, "ci"), {".github/workflows/ci.yml", "package.json", "pyproject.toml"})
        self.assertEqual(self.lane_files(out, "knowledge"),
                         {"CLAUDE.md", ".claude/rules/api.md", "knowledge/index.md", ".sdlc/todo.md", "pyproject.toml"})
        code = out["lanes"]["code"]
        size = os.path.getsize(self.path("src/orders.py"))
        self.assertEqual((code["count"], code["bytes"], code["tokens"]), (1, size, -(-size // 4)))

    def test_paths_narrow_scope_and_outside_paths_are_refused(self):
        self.write("src/a.py", "a = 1\n")
        self.write("lib/b.py", "b = 2\n")
        outside = os.path.realpath(os.path.join(self.root, "..", os.path.basename(self.root) + "-outside"))
        os.makedirs(outside, exist_ok=True)
        self.addCleanup(lambda: os.path.isdir(outside) and __import__("shutil").rmtree(outside, ignore_errors=True))
        with open(os.path.join(outside, "secret.py"), "w", encoding="utf-8") as f:
            f.write("TOKEN = 'outside'\n")
        os.symlink(outside, self.path("linked"))
        out = self.scan("src")
        self.assertEqual(self.lane_files(out, "code"), {"src/a.py"})
        for bad in (outside, "../x", "linked", "missing"):
            msg = self.scan(bad, code=2)
            self.assertIn("not run:", msg)
            self.assertNotIn("TOKEN", msg)

    def test_large_code_lane_splits_and_agents_are_capped(self):
        for folder in ("api", "jobs", "web"):
            for i in range(2):
                self.write(f"{folder}/m{i}.py", "x = 1\n" * 100)  # 600 bytes, 150 tokens each
        out = self.scan("--chunk-tokens", "300")
        code = [a for a in out["plan"]["agents"] if a["lane"] == "code"]
        self.assertEqual(len(code), 3)
        for a in code:
            self.assertLessEqual(a["tokens"], 300)
        self.assertEqual(len({f.split("/")[0] for a in code for f in a["files"]}), 3)
        self.assertFalse(out["plan"]["capped"])
        out = self.scan("--chunk-tokens", "150", "--max-agents", "4")
        self.assertEqual(len(out["plan"]["agents"]), 4)
        self.assertTrue(out["plan"]["capped"])
        self.assertIn("/sdlc:code-health <path>", out["plan"]["note"])

    def test_duplicate_blocks_across_folders_are_leads(self):
        self.write("api/pricing.py", "import x\n\n" + BLOCK + "done = 1\n")
        self.write("jobs/invoice.py", "# job\n" + BLOCK)
        self.write("web/short.py", "".join(BLOCK.splitlines(True)[:5]))
        self.write("web/also_short.py", "".join(BLOCK.splitlines(True)[:5]))
        self.write("web/braces.js", "}\n}\n\n)\n}\n];\n}\n")
        self.write("web/braces2.js", "}\n}\n\n)\n}\n];\n}\n")
        out = self.scan()
        self.assertEqual(len(out["duplicates"]), 1, out["duplicates"])
        lead = out["duplicates"][0]
        self.assertEqual(lead["lines"], 8)
        places = sorted((p["file"], p["start"], p["end"]) for p in lead["places"])
        self.assertEqual(places, [("api/pricing.py", 3, 10), ("jobs/invoice.py", 2, 9)])

    def test_missing_paths_in_knowledge_are_leads(self):
        self.write("src/app.py", "x = 1\n")
        self.write("docs/guide.md", "# Guide\n")
        self.write("CLAUDE.md", "# Repo\n\nEntry is `src/app.py`.\nOld entry `src/gone.py:12` moved.\n"
                                "See [guide](docs/guide.md) and [old](docs/missing.md#part).\n"
                                "Web: [site](https://example.com/a/b), [here](#anchor), `<feature>/state.md`.\n")
        self.write("docs/sub/page.md", "Up: [guide](../guide.md), [lost](../lost.md)\n")
        out = self.scan()
        leads = sorted((s["file"], s["line"], s["ref"]) for s in out["stale_refs"])
        self.assertEqual(leads, [("CLAUDE.md", 4, "src/gone.py"), ("CLAUDE.md", 5, "docs/missing.md"),
                                 ("docs/sub/page.md", 1, "../lost.md")])

    def test_linked_out_and_binary_files_are_not_read(self):
        outside = os.path.realpath(os.path.join(self.root, "..", os.path.basename(self.root) + "-ext"))
        os.makedirs(outside, exist_ok=True)
        self.addCleanup(lambda: __import__("shutil").rmtree(outside, ignore_errors=True))
        with open(os.path.join(outside, "notes.md"), "w", encoding="utf-8") as f:
            f.write("SECRET-OUTSIDE `src/nope.py`\n" + BLOCK)
        os.makedirs(self.path("knowledge"))
        os.symlink(os.path.join(outside, "notes.md"), self.path("knowledge/notes.md"))
        self.write("src/app.py", BLOCK)
        with open(self.path("src/blob.py"), "wb") as f:
            f.write(b"\x00\x01binary" * 10)
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root, "--format", "json"],
                           capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("SECRET-OUTSIDE", p.stdout)
        out = json.loads(p.stdout)
        not_read = {n["file"] for n in out["not_read"]}
        self.assertEqual(not_read, {"knowledge/notes.md", "src/blob.py"})
        self.assertEqual(out["stale_refs"], [])
        self.assertEqual(out["duplicates"], [])
        self.assertNotIn("src/blob.py", self.lane_files(out, "code"))

    def test_folder_without_git_is_walked(self):
        self.write("src/app.py", "x = 1\n")
        for skipped in (".git/hooks/x.py", "node_modules/p/i.js", "vendor/v.go", "dist/d.js", "build/b.py",
                        ".venv/lib/s.py", "target/t.rs"):
            self.write(skipped, "y = 2\n")
        out = self.scan()
        self.assertFalse(out["git"])
        self.assertEqual(self.lane_files(out, "code"), {"src/app.py"})

    def test_ignore_entries_and_last_report(self):
        self.write("src/app.py", "x = 1\n")
        self.write(".sdlc/code-health-ignore.md",
                   "# Code health: dismissed findings\n\n"
                   "- duplicated logic · src/app.py · totals computed twice — generated code, regenerated on build"
                   " (2026-11-20)\n"
                   "- not a valid entry\n")
        self.write(".sdlc/.work/code-health/2026-10-01.md", "# old\n")
        self.write(".sdlc/.work/code-health/2026-11-02.md", "# newer\n")
        out = self.scan()
        self.assertEqual(out["ignore"]["entries"], [{
            "area": "duplicated logic", "path": "src/app.py", "title": "totals computed twice",
            "reason": "generated code, regenerated on build", "date": "2026-11-20"}])
        self.assertEqual(out["ignore"]["skipped"], [{"line": 4, "text": "- not a valid entry"}])
        self.assertEqual(out["last_report"], ".sdlc/.work/code-health/2026-11-02.md")
        os.remove(self.path(".sdlc/code-health-ignore.md"))
        out = self.scan()
        self.assertEqual((out["ignore"]["entries"], out["ignore"]["skipped"]), ([], []))


class CodeHealthTextTest(ProjectTestCase):
    def test_command_runs_doctor_waits_for_go_and_never_edits(self):
        text = read("commands/code-health.md")
        for needle in ("scripts/doctor.py", "scripts/code_health.py", "code-health-auditor", "wait for the user's go",
                       "never edits code", ".sdlc/.work/code-health/", ".sdlc/code-health-ignore.md", "`new`",
                       "`still open`", "`gone`", "sdlc:todo", "/sdlc:start", "sonnet"):
            self.assertIn(needle, text, needle)

    def test_agent_requires_evidence_and_confidence(self):
        text = read("agents/code-health-auditor.md")
        for needle in ("Duplicated logic", "Slow data access", "Duplicated tests", "Tests run more than needed",
                       "CI waste", "Leftovers of a replaced rule", "Stale knowledge", "Dead code", "path:line",
                       "Cost", "Action", "Effort", "Confidence", "drop", "ignore", "/hunt", "/audit", "Never edit"):
            self.assertIn(needle, text, needle)
        self.assertIn("tools: Glob, Grep, Read", text)

    def test_host_copies_exist_and_are_current(self):
        for rel in ("hosts/skills/code-health/SKILL.md", "hosts/cursor/agents/code-health-auditor.md"):
            self.assertTrue(os.path.isfile(os.path.join(PLUGIN_ROOT, rel)), rel)
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "hosts.py"), "check"],
                           capture_output=True, encoding="utf-8", cwd=PLUGIN_ROOT)
        self.assertEqual((p.returncode, json.loads(p.stdout)), (0, {"stale": []}), p.stderr)

    def test_brownfield_setup_offers_a_first_run(self):
        text = read("skills/setting-up-projects/references/brownfield.md")
        self.assertIn("`code-health`", text)
        section = text.split("## `code-health`", 1)[1]
        for needle in ("/sdlc:code-health", "optional", "yes", "never run it unasked"):
            self.assertIn(needle, section, needle)
