"""bench.py report: per-feature metrics by arm, the verdicts, outcome counts and the thresholds file's hash (AC-010)."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from bench_helpers import BENCH
from helpers import PLUGIN_ROOT, rmtree

from bench import report

THRESHOLDS = os.path.join(PLUGIN_ROOT, "bench", "thresholds.json")


def blob_hash(path):
    with open(path, "rb") as f:
        data = f.read()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def run_rec(feature, arm, rnd, cost, wall, outcome="finished", detail=""):
    return {"id": f"{feature}.{arm}.r{rnd}", "feature": feature, "arm": arm, "round": rnd,
            "ref": {"previous": "v1", "candidate": "v2", "vanilla": None}[arm], "cost": cost, "wall_s": wall,
            "outcome": outcome, "outcome_detail": detail}


def score_rec(feature, arm, rnd, mut, hidden=(3, 4), green=True, outside=2):
    m = {"score": mut, "killed": None, "total": 4, "survived": [], "timed_out": [],
         "na_reason": None if mut is not None else "no tests"}
    return {"id": f"{feature}.{arm}.r{rnd}", "feature": feature, "arm": arm, "round": rnd, "mutation": m,
            "hidden": {"passed": hidden[0], "total": hidden[1]}, "existing_green": green, "lines_changed": 10,
            "lines_outside_request": outside}


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.out = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-report-"))
        self.addCleanup(rmtree, self.out)

    def report(self, *extra):
        return subprocess.run([sys.executable, BENCH, "report", "--out", self.out, *extra], capture_output=True,
                              text=True, encoding="utf-8", timeout=120)

    def read(self):
        with open(os.path.join(self.out, "report.md"), encoding="utf-8") as f:
            md = f.read()
        with open(os.path.join(self.out, "results.json"), encoding="utf-8") as f:
            return md, json.load(f)

    def full_area(self):
        with open(os.path.join(self.out, "plan.json"), "w", encoding="utf-8") as f:
            json.dump({"tier": "full", "seed": 0, "previous": "v1", "candidate": "v2", "runs": []}, f)
        runs, scores = [], []
        for rnd in (1, 2, 3):
            runs.append(run_rec("alpha", "previous", rnd, 1.0, 100))
            runs.append(run_rec("alpha", "candidate", rnd, 0.85, 99))
            runs.append(run_rec("alpha", "vanilla", rnd, 0.3, 40))
            scores.append(score_rec("alpha", "previous", rnd, [0.2, 0.25, 0.2][rnd - 1]))
            scores.append(score_rec("alpha", "candidate", rnd, [0.9, 0.85, 0.9][rnd - 1], hidden=(4, 4)))
            scores.append(score_rec("alpha", "vanilla", rnd, None, green=False))
        runs[-2] = run_rec("alpha", "candidate", 3, 0.85, 99, "stopped", "trust_anchor")
        runs.append(run_rec("alpha", "previous", 4, 1.0, 100, "failed", "timeout"))
        write_jsonl(os.path.join(self.out, "runs.jsonl"), runs)
        write_jsonl(os.path.join(self.out, "scores.jsonl"), scores)
        judgments = []
        for i in range(6):  # the two judges disagree half the time: kappa below 0.6
            judgments.append({"pair": f"alpha.r{i}", "judge": "opus", "winner_arm": "candidate"})
            judgments.append({"pair": f"alpha.r{i}", "judge": "sonnet",
                              "winner_arm": "candidate" if i % 2 else "previous"})
        write_jsonl(os.path.join(self.out, "judgments.jsonl"), judgments)

    def test_report_has_metrics_verdicts_outcomes_and_threshold_hash(self):
        self.full_area()
        p = self.report("--seed", "3")
        self.assertEqual(p.returncode, 0, p.stderr)
        md, res = self.read()
        h = blob_hash(THRESHOLDS)
        if shutil.which("git"):
            self.assertEqual(h, subprocess.run(["git", "hash-object", THRESHOLDS], capture_output=True, text=True,
                                               check=True).stdout.strip())
        self.assertIn(h, md)
        self.assertIn("bench/thresholds.json", md)
        self.assertEqual(res["thresholds"]["blob"], h)
        self.assertIn("2026-11-03", md)  # prices.json's as_of
        a = res["features"]["alpha"]
        self.assertEqual(a["arms"]["previous"]["runs"], 4)
        self.assertEqual(a["arms"]["candidate"]["cost_median"], 0.85)
        self.assertEqual(a["arms"]["vanilla"]["mutation_na"], 3)
        self.assertEqual(a["arms"]["candidate"]["hidden_passed"], 12)
        self.assertEqual(a["arms"]["vanilla"]["existing_green"], 0)
        self.assertEqual(a["arms"]["candidate"]["outcomes"],
                         {"finished": 2, "stopped": {"trust_anchor": 1}, "failed": {}})
        self.assertEqual(a["arms"]["previous"]["outcomes"]["failed"], {"timeout": 1})
        self.assertEqual(a["verdicts"]["cost"]["verdict"], "better")      # exactly 15% lower
        self.assertEqual(a["verdicts"]["wall"]["verdict"], "no call")     # 1% lower
        self.assertEqual(a["verdicts"]["mutation"]["verdict"], "better")
        for text in ("## alpha", "| vanilla", "| candidate (v2)", "| previous (v1)", "trust_anchor 1", "timeout 1",
                     "cost: better", "wall time: no call", "mutation score: better", "12/12"):
            self.assertIn(text, md)
        self.assertLess(res["judging"]["kappa"], 0.6)
        self.assertEqual(res["judging"]["call"], "no call")
        self.assertIn("judged quality: no call", md)
        # the same seed gives the same interval
        self.assertEqual(self.report("--seed", "3").returncode, 0)
        self.assertEqual(self.read()[1]["features"]["alpha"]["verdicts"]["mutation"]["low"],
                         a["verdicts"]["mutation"]["low"])

    def test_missing_files_are_named_not_fatal(self):
        write_jsonl(os.path.join(self.out, "runs.jsonl"), [run_rec("beta", "previous", 1, 1.0, 10)])
        p = self.report()
        self.assertEqual(p.returncode, 0, p.stderr)
        md, res = self.read()
        for name in ("plan.json", "scores.jsonl", "judgments.jsonl"):
            self.assertIn(f"no {name}", md)
            self.assertIn(name, res["missing"])
        self.assertIn("## beta", md)
        self.assertIsNone(res["judging"])
        self.assertEqual(res["features"]["beta"]["verdicts"]["cost"]["verdict"], "no call")

    def test_empty_area_and_no_area(self):
        p = self.report()
        self.assertEqual(p.returncode, 0, p.stderr)
        md, res = self.read()
        self.assertIn("no runs.jsonl", md)
        self.assertEqual(res["features"], {})
        gone = os.path.join(self.out, "nope")
        p = subprocess.run([sys.executable, BENCH, "report", "--out", gone], capture_output=True, text=True,
                           encoding="utf-8", timeout=60)
        self.assertEqual(p.returncode, 2)
        self.assertTrue(p.stderr.startswith("bench: "), p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_blob_hash_matches_git(self):
        self.assertEqual(report.blob_hash(b"hello\n"), "ce013625030ba8dba906f756967f9e9ca394464a")


if __name__ == "__main__":
    unittest.main()
