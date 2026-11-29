"""scripts/code_health.py, code review r1 of 2026-11-29-l-health-check: every path it reads, names or lets the
command write is checked where its links lead; git's names arrive intact; one lead per duplicated block."""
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


class CodeHealthReviewTest(ProjectTestCase):
    def run_scan(self, *args, root=None):
        p = subprocess.run([sys.executable, SCRIPT, "--root", root or self.root, *args], capture_output=True,
                           encoding="utf-8", errors="replace")
        self.assertNotIn("Traceback", p.stdout + p.stderr)
        return p

    def scan(self, *args):
        p = self.run_scan(*args)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return json.loads(p.stdout)

    def outside(self):
        out = os.path.realpath(os.path.join(self.root, "..", os.path.basename(self.root) + "-out"))
        os.makedirs(out, exist_ok=True)
        self.addCleanup(shutil.rmtree, out, ignore_errors=True)
        return out

    def git(self):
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
        self.git()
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
        self.git()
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
        self.assertIn("tools: Glob, Grep, Read\n", agent)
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


class CodeHealthSecurityReviewTest(ProjectTestCase):
    def scan(self):
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root], capture_output=True, encoding="utf-8",
                           errors="replace", timeout=20)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return json.loads(p.stdout)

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


class CodeHealthRound2Test(ProjectTestCase):
    def scan(self, *args):
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root, *args], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=20)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return json.loads(p.stdout)

    def test_the_report_path_skips_any_existing_name_links_included(self):  # R2-1
        import datetime
        day = datetime.date.today().isoformat()
        os.makedirs(self.path(".sdlc/.work/code-health"))
        self.assertEqual(self.scan()["writes"]["report"], f".sdlc/.work/code-health/{day}.md")
        os.symlink(self.path("nowhere/x.md"), self.path(f".sdlc/.work/code-health/{day}.md"))  # dangling
        self.write(f".sdlc/.work/code-health/{day}-2.md", "# earlier run\n")
        self.assertEqual(self.scan()["writes"]["report"], f".sdlc/.work/code-health/{day}-3.md")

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
