"""bench.transcripts: cost summed over every transcript segment, with the result's figure as fallback (BENCH-07 AC-004)."""
import json
import os
import re
import shutil
import tempfile
import unittest

import bench_helpers  # noqa: F401  (puts the repo root on sys.path)
from bench import transcripts

PRICES = {"models": {"claude-sonnet-5-5": {"input": 2, "output": 10, "cache_read": 0.1, "cache_write_5m": 2.5,
                                           "cache_write_1h": 4},
                     "claude-opus-5-5": {"input": 4, "output": 20, "cache_read": 0.2, "cache_write_5m": 5,
                                         "cache_write_1h": 8}},
          "families": {}}


def line(mid, model, inp=0, out=0, cr=0, cw5=0, cw1=0):
    return json.dumps({"type": "assistant", "timestamp": "2026-12-11T10:00:00Z", "message": {
        "id": mid, "model": model, "usage": {
            "input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cr,
            "cache_creation_input_tokens": cw5 + cw1,
            "cache_creation": {"ephemeral_5m_input_tokens": cw5, "ephemeral_1h_input_tokens": cw1}}}}) + "\n"


class TranscriptCostTest(unittest.TestCase):

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-tx-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = os.path.join(self.tmp, "runs", "r.1", "repo")
        os.makedirs(self.repo)
        self.root = os.path.join(self.tmp, "projects")

    def test_cost_sums_every_segment_with_result_fallback(self):
        d = os.path.join(self.root, re.sub(r"[^A-Za-z0-9]", "-", self.repo))
        os.makedirs(os.path.join(d, "s1", "subagents"))
        with open(os.path.join(d, "s1.jsonl"), "w", encoding="utf-8") as f:
            # the same message id twice (one line per content block): counted once, last usage wins
            f.write(line("a", "claude-sonnet-5-5", inp=10, out=100))
            f.write(line("a", "claude-sonnet-5-5", inp=1000, out=1000, cr=1000, cw5=1000))
            f.write("not json\n")
        with open(os.path.join(d, "s1", "subagents", "agent-x.jsonl"), "w", encoding="utf-8") as f:
            f.write(line("b", "claude-opus-5-5", out=1000, cw1=1000))
        with open(os.path.join(d, "s2.jsonl"), "w", encoding="utf-8") as f:  # a later segment of the run
            f.write(line("c", "claude-sonnet-5-5", out=1000))
        got = transcripts.run_cost(self.root, self.repo, "s1", {"total_cost_usd": 0.001}, PRICES)
        sonnet = (1000 * 2 + 1000 * 10 + 1000 * 0.1 + 1000 * 2.5) / 1e6 + 1000 * 10 / 1e6
        opus = (1000 * 20 + 1000 * 8) / 1e6
        self.assertEqual(got["cost_source"], "transcripts")
        self.assertAlmostEqual(got["cost"], sonnet + opus, places=9)
        self.assertAlmostEqual(got["by_model"]["claude-opus-5-5"]["cost"], opus, places=9)
        self.assertEqual(got["by_model"]["claude-sonnet-5-5"]["output"], 2000)
        self.assertEqual(got["segments"], 3)
        self.assertEqual(got["api_calls"], 3)
        self.assertEqual(got["result_cost"], 0.001)

        # no transcript anywhere: the result's figure, marked so
        other = os.path.join(self.tmp, "runs", "r.2", "repo")
        os.makedirs(other)
        got = transcripts.run_cost(self.root, other, "s9", {"total_cost_usd": 0.42}, PRICES)
        self.assertEqual(got["cost_source"], "result")
        self.assertEqual(got["cost"], 0.42)

        # folder name shortened by Claude Code: found by the session's file
        moved = os.path.join(self.root, "shortened-name")
        os.makedirs(moved)
        with open(os.path.join(moved, "s7.jsonl"), "w", encoding="utf-8") as f:
            f.write(line("d", "claude-sonnet-5-5", out=1000))
        got = transcripts.run_cost(self.root, other, "s7", None, PRICES)
        self.assertEqual(got["cost_source"], "transcripts")
        self.assertAlmostEqual(got["cost"], 0.01, places=9)

    def test_unknown_model_is_listed_not_priced_silently(self):
        d = os.path.join(self.root, re.sub(r"[^A-Za-z0-9]", "-", self.repo))
        os.makedirs(d)
        with open(os.path.join(d, "s1.jsonl"), "w", encoding="utf-8") as f:
            f.write(line("a", "claude-mystery-9", out=1000))
        got = transcripts.run_cost(self.root, self.repo, "s1", None, PRICES)
        self.assertEqual(got["unpriced_models"], ["claude-mystery-9"])

    def test_shipped_price_table_prices_the_current_models(self):
        prices = transcripts.load_prices()
        for model in ("claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5", "claude-fable-5-2"):
            self.assertIsNotNone(transcripts.price_for(prices, model), model)


if __name__ == "__main__":
    unittest.main()
