"""bench.py report, review round 1: partial or unpriced costs are shown and make no cost call (M4)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from bench_helpers import BENCH
from helpers import rmtree
from test_bench_report import run_rec, score_rec, write_jsonl


class CostSourceTest(unittest.TestCase):
    def setUp(self):
        self.out = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-report-r1-"))
        self.addCleanup(rmtree, self.out)

    def report(self):
        return subprocess.run([sys.executable, BENCH, "report", "--out", self.out], capture_output=True, text=True,
                              encoding="utf-8", timeout=120)

    def read(self):
        with open(os.path.join(self.out, "report.md"), encoding="utf-8") as f:
            md = f.read()
        with open(os.path.join(self.out, "results.json"), encoding="utf-8") as f:
            return md, json.load(f)

    def area(self, candidate_extra):
        write_jsonl(os.path.join(self.out, "runs.jsonl"), self.runs(candidate_extra))
        write_jsonl(os.path.join(self.out, "scores.jsonl"), [score_rec("alpha", "candidate", 1, 0.5)])

    def runs(self, candidate_extra):
        runs = []
        for rnd in (1, 2, 3):
            prev = run_rec("alpha", "previous", rnd, 1.0, 100)
            prev.update(cost_source="transcripts", unpriced_models=[])
            cand = run_rec("alpha", "candidate", rnd, 0.5, 100)  # half the cost: "better" when it is trusted
            cand.update(cost_source="transcripts", unpriced_models=[])
            if rnd == 3:
                cand.update(candidate_extra)
            runs += [prev, cand]
        return runs

    def test_all_transcript_costs_still_make_a_call(self):
        self.area({})
        self.assertEqual(self.report().returncode, 0)
        md, res = self.read()
        self.assertEqual(res["features"]["alpha"]["verdicts"]["cost"]["verdict"], "better")
        self.assertEqual(res["features"]["alpha"]["arms"]["candidate"]["cost_sources"], {"transcripts": 3})
        self.assertIn("transcripts 3", md)

    def test_a_result_only_cost_makes_cost_no_call_and_is_counted(self):
        self.area({"cost_source": "result"})
        self.assertEqual(self.report().returncode, 0)
        md, res = self.read()
        a = res["features"]["alpha"]
        self.assertEqual(a["verdicts"]["cost"]["verdict"], "no call")
        self.assertIn("result", a["verdicts"]["cost"]["reason"])
        self.assertEqual(a["arms"]["candidate"]["cost_sources"], {"result": 1, "transcripts": 2})
        self.assertIn("result 1, transcripts 2", md)
        self.assertIn("cost: no call", md)
        self.assertIn("not from transcripts", md)

    def test_a_run_with_no_cost_makes_no_call(self):
        self.area({"cost_source": "none", "cost": None})
        self.assertEqual(self.report().returncode, 0)
        _, res = self.read()
        self.assertEqual(res["features"]["alpha"]["verdicts"]["cost"]["verdict"], "no call")
        self.assertEqual(res["features"]["alpha"]["arms"]["candidate"]["cost_sources"], {"none": 1, "transcripts": 2})

    def test_unpriced_models_are_listed_and_make_no_call(self):
        self.area({"unpriced_models": ["claude-mystery-9"]})
        self.assertEqual(self.report().returncode, 0)
        md, res = self.read()
        a = res["features"]["alpha"]
        self.assertEqual(a["verdicts"]["cost"]["verdict"], "no call")
        self.assertEqual(a["arms"]["candidate"]["unpriced_models"], ["claude-mystery-9"])
        self.assertIn("claude-mystery-9", md)
        self.assertIn("priced at $0", md)

    def test_the_previous_side_counts_too(self):
        runs = self.runs({})
        runs[0].update(cost_source="result")
        write_jsonl(os.path.join(self.out, "runs.jsonl"), runs)
        self.assertEqual(self.report().returncode, 0)
        self.assertEqual(self.read()[1]["features"]["alpha"]["verdicts"]["cost"]["verdict"], "no call")


if __name__ == "__main__":
    unittest.main()
