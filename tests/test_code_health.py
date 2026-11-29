"""scripts/code_health.py and /sdlc:code-health: the facts a whole-codebase audit starts from (lanes, cost, agent plan,
duplicate and stale-reference leads, the ignore file, the last report), the command and agent text, and what its
reviews hardened: every path it reads, names or lets the command write is checked where its links lead."""
import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

from helpers import PLUGIN_ROOT, ProjectTestCase

SCRIPT = os.path.join(PLUGIN_ROOT, "scripts", "code_health.py")
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import code_health  # noqa: E402

BLOCK = "".join(f"total_{i} = compute(order_{i}, rate={i})\n" for i in range(8))


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


class ScanCase(ProjectTestCase):
    """The scan, run as the command runs it: never a traceback."""

    def run_scan(self, *args, root=None):
        p = subprocess.run([sys.executable, SCRIPT, "--root", root or self.root, *args], capture_output=True,
                           encoding="utf-8", errors="replace", cwd=self.root, timeout=60)
        self.assertNotIn("Traceback", p.stdout + p.stderr)
        return p

    def scan(self, *args, code=0):
        p = self.run_scan(*args)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        return json.loads(p.stdout) if code == 0 else p.stdout + p.stderr


class CodeHealthScanTest(ScanCase):
    def init_repo(self):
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
        self.init_repo()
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
        self.assertIn("tools: Glob, Grep, Read\n", text)  # and no shell (code review r1 CR-2)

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


class CodeHealthPlanTest(ScanCase):
    def test_a_capped_plan_keeps_every_lane(self):
        for i in range(6):
            self.write(f"src/m{i}.py", "x = 1\n" * 100)
        self.write("tests/test_a.py", "def test_a():\n    pass\n")
        self.write(".github/workflows/ci.yml", "on: push\n")
        self.write("CLAUDE.md", "# Repo\n")
        plan = self.scan("--chunk-tokens", "150", "--max-agents", "4")["plan"]
        self.assertEqual([a["lane"] for a in plan["agents"]], ["code", "tests", "ci", "knowledge"])
        self.assertTrue(plan["capped"])
        self.assertEqual(plan["left_out"], ["code-2", "code-3", "code-4", "code-5", "code-6"])

    def test_a_chunk_fills_before_the_next_starts(self):
        for folder in ("a", "b", "c"):
            self.write(f"{folder}/m.py", "x = 1\n" * 100)  # 150 tokens each
        code = [a for a in self.scan("--chunk-tokens", "300")["plan"]["agents"] if a["lane"] == "code"]
        self.assertEqual([len(a["files"]) for a in code], [2, 1])

    def test_backticked_path_needs_a_real_folder_and_one_git_tracks(self):
        self.write("src/app.py", "x = 1\n")
        self.write(".gitignore", ".work/\n")
        self.write("CLAUDE.md", "Gone: `src/old.py`. Other repos: `acceptance/manifest.json`. Local: `.work/run.log`."
                                " Folder: `src/`.\n")
        subprocess.run(["git", "-C", self.root, "init", "-q"], check=True, capture_output=True)
        os.makedirs(self.path(".work"))
        refs = [s["ref"] for s in self.scan()["stale_refs"]]
        self.assertEqual(refs, ["src/old.py"])


class CodeHealthReviewTest(ScanCase):
    def outside(self):
        out = os.path.realpath(os.path.join(self.root, "..", os.path.basename(self.root) + "-out"))
        os.makedirs(out, exist_ok=True)
        self.addCleanup(shutil.rmtree, out, ignore_errors=True)
        return out

    def init_repo(self):
        subprocess.run(["git", "-C", self.root, "init", "-q"], check=True, capture_output=True)

    # CR-1: the last report, the ignore file and the reports folder, each checked where its links lead
    def test_a_report_or_write_place_linked_out_is_refused(self):
        out = self.outside()
        with open(os.path.join(out, "2026-11-01.md"), "w", encoding="utf-8") as f:
            f.write("OUTSIDE-REPORT\n")
        with open(os.path.join(out, "ignore.md"), "w", encoding="utf-8") as f:
            f.write("- dead code · a.py · x — y (2026-11-01)\n")
        os.makedirs(self.path(".sdlc/.work/code-health"))
        os.symlink(os.path.join(out, "2026-11-01.md"), self.path(".sdlc/.work/code-health/2026-11-01.md"))
        os.symlink(os.path.join(out, "ignore.md"), self.path(".sdlc/code-health-ignore.md"))
        r = self.scan()
        self.assertIsNone(r["last_report"])
        self.assertEqual(r["ignore"]["entries"], [])
        self.assertEqual(set(r["writes"]["refused"]), {".sdlc/code-health-ignore.md"})
        os.remove(self.path(".sdlc/.work/code-health/2026-11-01.md"))
        os.rmdir(self.path(".sdlc/.work/code-health"))
        os.symlink(out, self.path(".sdlc/.work/code-health"))
        r = self.scan()
        self.assertIsNone(r["last_report"])
        self.assertIn(".sdlc/.work/code-health", r["writes"]["refused"])
        self.assertNotIn("OUTSIDE-REPORT", json.dumps(r))

    def test_writable_places_are_named_when_fine(self):
        r = self.scan()
        r["writes"].pop("report")  # the dated name: test_the_report_path_skips_any_existing_name_links_included
        self.assertEqual(r["writes"], {"report_dir": ".sdlc/.work/code-health",
                                       "ignore_file": ".sdlc/code-health-ignore.md", "refused": {}})

    # CR-3: another drive is outside, never a traceback
    def test_a_path_on_another_drive_is_refused(self):
        with mock.patch.object(code_health.os.path, "relpath", side_effect=ValueError("path is on mount 'D:'")):
            with self.assertRaises(SystemExit) as e:
                code_health.scope(self.root, ["D:\\other"])
        self.assertEqual(e.exception.code, 2)

    # CR-4: git quotes non-ASCII names unless -z
    def test_non_ascii_file_names_are_scanned(self):
        self.write("src/café.py", "x = 1\n")
        self.write("docs/notes.md", "Gone: `src/naïve/old.py`.\n")
        os.makedirs(self.path("src/naïve"))
        self.init_repo()
        r = self.scan()
        self.assertEqual(r["lanes"]["code"]["files"], ["src/café.py"])
        self.assertEqual([s["ref"] for s in r["stale_refs"]], ["src/naïve/old.py"])

    # CR-5: one lead per block, naming every place
    def test_a_block_in_three_places_is_one_lead(self):
        for name in ("a/x.py", "b/y.py", "c/z.py"):
            self.write(name, BLOCK)
        r = self.scan()
        self.assertEqual(len(r["duplicates"]), 1)
        self.assertEqual(sorted(p["file"] for p in r["duplicates"][0]["places"]), ["a/x.py", "b/y.py", "c/z.py"])

    # CR-8: a build file that is code is in both lanes
    def test_a_build_file_that_is_code_is_in_ci_and_code(self):
        self.write("noxfile.py", "import nox\n")
        r = self.scan()
        self.assertIn("noxfile.py", r["lanes"]["ci"]["files"])
        self.assertIn("noxfile.py", r["lanes"]["code"]["files"])

    # CR-9: a missing root and an unlistable reports folder
    def test_a_missing_root_is_refused(self):
        p = self.run_scan(root=self.path("nope"))
        self.assertEqual(p.returncode, 2)
        self.assertIn("not run:", p.stdout)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "chmod has no effect")
    def test_an_unlistable_reports_folder_is_no_report(self):
        os.makedirs(self.path(".sdlc/.work/code-health"))
        os.chmod(self.path(".sdlc/.work/code-health"), 0)
        self.addCleanup(os.chmod, self.path(".sdlc/.work/code-health"), 0o755)
        self.assertIsNone(self.scan()["last_report"])

    # CR-10: stale leads are capped
    def test_stale_reference_leads_are_capped(self):
        os.makedirs(self.path("src"))
        self.write("CLAUDE.md", "".join(f"`src/gone{i}.py`\n" for i in range(150)))
        r = self.scan()
        self.assertEqual((len(r["stale_refs"]), r["stale_refs_left_out"]), (100, 50))

    # CR-12: a scope path that is a link names itself
    def test_a_scope_path_that_is_a_link_is_refused(self):
        self.write("real/a.py", "x = 1\n")
        os.symlink(self.path("real"), self.path("alias"))
        p = self.run_scan("alias")
        self.assertEqual(p.returncode, 2)
        self.assertIn("not run: alias is a link", p.stdout)

    # CR-13: a git repo whose git fails is said so, not silently walked
    def test_a_git_failure_is_reported(self):
        self.write("src/a.py", "x = 1\n")
        self.init_repo()
        with open(self.path(".git/HEAD"), "w", encoding="utf-8") as f:
            f.write("garbage\n")
        r = self.scan()
        self.assertFalse(r["git"])
        self.assertTrue(r["git_error"])


class CodeHealthCommandReviewTest(unittest.TestCase):
    def read(self, rel):
        with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
            return f.read()

    def test_agents_have_no_shell_and_get_the_not_read_list(self):  # CR-2
        agent = self.read("agents/code-health-auditor.md")
        self.assertIn("not_read", agent)
        command = self.read("commands/code-health.md")
        self.assertIn("`not_read`", command)
        self.assertIn("`writes.refused`", command)  # CR-1: the command writes nowhere the scan refused

    def test_scope_paths_are_quoted(self):  # CR-11
        self.assertNotIn("code_health.py\" $ARGUMENTS", self.read("commands/code-health.md"))

    def test_setup_report_names_the_offer(self):  # CR-7
        skill = self.read("skills/setting-up-projects/SKILL.md")
        report = skill.split("## Report", 1)[1]
        self.assertIn("/sdlc:code-health", report)


class CodeHealthSecurityReviewTest(ScanCase):
    @unittest.skipUnless(hasattr(os, "mkfifo"), "no FIFOs here")
    def test_a_fifo_is_not_read_and_never_hangs(self):  # SEC-5
        os.makedirs(self.path("src"))
        os.mkfifo(self.path("src/pipe.py"))
        r = self.scan()
        self.assertEqual([n["file"] for n in r["not_read"]], ["src/pipe.py"])

    def test_the_duplicate_scan_skips_past_its_line_budget(self):  # SEC-6
        with mock.patch.object(code_health, "MAX_DUP_LINES", 10):
            dups, more, skipped = code_health.duplicate_leads({"a.py": BLOCK, "b.py": BLOCK})
        self.assertEqual((dups, more, skipped), ([], 0, True))
        dups, _, skipped = code_health.duplicate_leads({"a.py": BLOCK, "b.py": BLOCK})
        self.assertEqual((len(dups), skipped), (1, False))

    def test_one_odd_path_keeps_the_git_ignore_filter_for_the_rest(self):  # SEC-7
        self.write(".gitignore", "*.log\n")
        os.makedirs(self.path("src"))
        subprocess.run(["git", "-C", self.root, "init", "-q"], check=True, capture_output=True)
        self.assertEqual(code_health.git_ignored(self.root, ["../outside.log", "src/run.log", "src/a.py"]),
                         {"src/run.log"})


class CodeHealthRound2Test(ScanCase):
    def test_the_report_path_skips_any_existing_name_links_included(self):  # R2-1; a time in the name (round 2)
        import datetime
        from unittest import mock
        stamp = "2026-11-29-083015"
        os.makedirs(self.path(".sdlc/.work/code-health"))
        when = datetime.datetime(2026, 11, 29, 8, 30, 15)  # built before the class is patched
        with mock.patch.object(code_health.datetime, "datetime") as clock:
            clock.now.return_value = when
            self.assertEqual(code_health.writes(self.root)["report"], f".sdlc/.work/code-health/{stamp}.md")
            os.symlink(self.path("nowhere/x.md"), self.path(f".sdlc/.work/code-health/{stamp}.md"))  # dangling
            self.write(f".sdlc/.work/code-health/{stamp}-2.md", "# earlier run\n")
            self.assertEqual(code_health.writes(self.root)["report"], f".sdlc/.work/code-health/{stamp}-3.md")

    def test_an_ignore_file_that_is_any_link_is_refused(self):  # R2-1
        self.write("src/app.py", "x = 1\n")
        os.makedirs(self.path(".sdlc"))
        os.symlink(self.path("src/app.py"), self.path(".sdlc/code-health-ignore.md"))
        r = self.scan()
        self.assertIn(".sdlc/code-health-ignore.md", r["writes"]["refused"])
        self.assertEqual(r["ignore"]["entries"], [])

    def test_every_link_in_the_repo_is_listed_for_the_agents(self):  # R2-2
        self.write("src/app.py", "x = 1\n")
        self.write("other/real.md", "x\n")
        os.symlink(self.path("other/real.md"), self.path("other/alias.md"))
        os.symlink("/etc/hosts", self.path("other/hosts.json"))
        r = self.scan("src")
        self.assertEqual(r["links"], ["other/alias.md", "other/hosts.json"])

    def test_a_write_place_under_any_link_is_refused(self):  # security R2-3
        self.write("src/keep/app.py", "x = 1\n")
        os.makedirs(self.path(".sdlc"))
        os.symlink(self.path("src/keep"), self.path(".sdlc/.work"))
        r = self.scan()
        self.assertIn(".sdlc/.work/code-health", r["writes"]["refused"])
        self.assertIsNone(r["writes"]["report"])
        self.assertIsNone(r["last_report"])

    def test_paths_through_a_link_never_reach_git_and_the_fallback_is_bounded(self):  # security R2-4
        self.write(".gitignore", "*.log\n")
        self.write("real/a.py", "x = 1\n")
        os.symlink(self.path("real"), self.path("alias"))
        subprocess.run(["git", "-C", self.root, "init", "-q"], check=True, capture_output=True)
        calls = []
        real_git = code_health.git

        def counting(root, *args, **kw):
            calls.append(args)
            return real_git(root, *args, **kw)
        with mock.patch.object(code_health, "git", counting):
            got = code_health.git_ignored(self.root, ["alias/x.log", "src/run.log", "src/a.py"])
        self.assertEqual(got, {"src/run.log"})
        self.assertEqual(len(calls), 1)
        with mock.patch.object(code_health, "git", return_value=(128, "", "fatal")) as g:
            code_health.git_ignored(self.root, [f"src/{i}.log" for i in range(500)])
        self.assertLessEqual(g.call_count, 1 + code_health.MAX_IGNORE_CHECKS)

    def test_links_git_ignores_are_listed_too(self):  # code review r3 R3-1
        self.write(".gitignore", "secrets\n")
        self.write("src/a.py", "x = 1\n")
        os.symlink("/etc", self.path("secrets"))
        subprocess.run(["git", "-C", self.root, "init", "-q"], check=True, capture_output=True)
        self.assertEqual(self.scan()["links"], ["secrets"])

    def test_a_report_folder_that_is_a_file_is_refused(self):  # code review r3 R3-2
        self.write(".sdlc/.work/code-health", "not a folder\n")
        r = self.scan()
        self.assertIn(".sdlc/.work/code-health", r["writes"]["refused"])
        self.assertIsNone(r["writes"]["report"])

    def test_links_in_skipped_folders_and_nested_repos_are_listed(self):  # security r3 R3-1
        self.write("node_modules/pkg/index.js", "x\n")
        os.symlink("/etc/hosts", self.path("node_modules/pkg/config.json"))
        self.write("nested/.git/HEAD", "ref: refs/heads/main\n")
        os.symlink("/etc/hosts", self.path("nested/config.yml"))
        self.write("sub/.git", "gitdir: ../.git/modules/sub\n")
        os.symlink("/etc/hosts", self.path("sub/settings.yml"))
        self.assertEqual(self.scan()["links"], ["nested/config.yml", "node_modules/pkg/config.json",
                                                "sub/settings.yml"])
