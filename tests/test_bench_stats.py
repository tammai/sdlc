"""bench/stats.py: median-change verdicts for cost and wall time, a seeded bootstrap for the mutation score (AC-008)."""
import unittest

import bench_helpers  # noqa: F401  (puts the repo root on sys.path)

from bench import stats

T = 0.15


class StatsTest(unittest.TestCase):
    def test_verdicts_by_threshold_and_seeded_bootstrap(self):
        prev = [1.0, 1.0, 1.0]
        # exactly 15% lower or higher is a call; 14.9% is not
        self.assertEqual(stats.median_verdict(prev, [0.85, 0.85, 0.85], T)["verdict"], "better")
        self.assertEqual(stats.median_verdict(prev, [0.851, 0.851, 0.851], T)["verdict"], "no call")
        self.assertEqual(stats.median_verdict(prev, [1.15, 1.15, 1.15], T)["verdict"], "worse")
        self.assertEqual(stats.median_verdict(prev, [1.149, 1.149, 1.149], T)["verdict"], "no call")
        v = stats.median_verdict([2.0, 4.0, 3.0], [1.0, 9.0, 2.0], T)
        self.assertEqual((v["previous_median"], v["candidate_median"]), (3.0, 2.0))
        self.assertAlmostEqual(v["change"], -1 / 3)
        self.assertEqual(v["verdict"], "better")
        # fewer than two runs a side: no call, whatever the change
        self.assertEqual(stats.median_verdict([1.0], [0.1, 0.1], T)["verdict"], "no call")
        self.assertEqual(stats.median_verdict([1.0, 1.0], [0.1], T)["verdict"], "no call")
        # missing values are left out before counting
        self.assertEqual(stats.median_verdict([1.0, None, 1.0], [0.5, None], T)["verdict"], "no call")

        low, high = [0.2, 0.3, 0.25, 0.2], [0.8, 0.9, 0.85, 0.9]
        a = stats.mean_verdict(low, high + [None], seed=7, resamples=2000, confidence=0.95)
        b = stats.mean_verdict(low, high + [None], seed=7, resamples=2000, confidence=0.95)
        self.assertEqual((a["low"], a["high"]), (b["low"], b["high"]))  # same seed, same interval
        self.assertGreater(a["low"], 0)
        self.assertEqual(a["verdict"], "better")
        self.assertEqual((a["n_candidate"], a["na_candidate"], a["na_previous"]), (4, 1, 0))
        self.assertAlmostEqual(a["difference"], 0.625)
        c = stats.mean_verdict(low, high, seed=8, resamples=2000, confidence=0.95)
        self.assertNotEqual((a["low"], a["high"]), (c["low"], c["high"]))  # another seed draws another sample
        self.assertEqual(stats.mean_verdict(high, low, seed=7, resamples=2000, confidence=0.95)["verdict"], "worse")
        mixed = stats.mean_verdict([0.5, 0.6, 0.4], [0.55, 0.45, 0.6], seed=7, resamples=2000, confidence=0.95)
        self.assertLessEqual(mixed["low"], 0)
        self.assertGreaterEqual(mixed["high"], 0)
        self.assertEqual(mixed["verdict"], "no call")
        one = stats.mean_verdict([0.1], [0.9, 0.9], seed=7, resamples=2000, confidence=0.95)
        self.assertEqual((one["verdict"], one["low"]), ("no call", None))

    def test_compare_reads_thresholds_and_zero_previous_median(self):
        th = {"cost_median_change": 0.15, "wall_median_change": 0.15,
              "bootstrap": {"resamples": 500, "confidence": 0.95}}
        prev = [{"cost": 1.0, "wall_s": 100}, {"cost": 1.0, "wall_s": 100}]
        cand = [{"cost": 2.0, "wall_s": 50}, {"cost": 2.0, "wall_s": 50}]
        v = stats.compare(prev, cand, [{"mutation": {"score": 0.5}}] * 2, [{"mutation": {"score": None}}] * 2,
                          th, seed=1)
        self.assertEqual((v["cost"]["verdict"], v["wall"]["verdict"], v["mutation"]["verdict"]),
                         ("worse", "better", "no call"))
        self.assertEqual(v["mutation"]["na_candidate"], 2)
        self.assertEqual(stats.median_verdict([0.0, 0.0], [1.0, 1.0], T)["verdict"], "no call")


if __name__ == "__main__":
    unittest.main()
