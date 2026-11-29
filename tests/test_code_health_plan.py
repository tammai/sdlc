"""scripts/code_health.py, from running it on the plugin's own repo: a capped plan keeps every lane, and a stale
reference lead needs a real folder and a path git doesn't ignore."""
import json
import os
import subprocess
import sys

from helpers import PLUGIN_ROOT, ProjectTestCase

SCRIPT = os.path.join(PLUGIN_ROOT, "scripts", "code_health.py")


class CodeHealthPlanTest(ProjectTestCase):
    def scan(self, *args):
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root, *args], capture_output=True,
                           encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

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
