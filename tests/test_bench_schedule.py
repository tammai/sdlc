"""bench.py plan: arms, tiers, interleaved rounds and the cost estimate (BENCH-07 AC-001)."""
import json
import unittest

from bench_helpers import BenchCase


class BenchScheduleTest(BenchCase):

    def plan(self, *extra):
        p = self.bench("plan", *self.common(), "--json", *extra)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return json.loads(p.stdout)

    def test_release_tier_plans_36_interleaved_runs_same_for_same_seed(self):
        plan = self.plan("--tier", "release", "--seed", "7")
        runs = plan["runs"]
        self.assertEqual(len(runs), 36)
        self.assertFalse(plan["judging"])
        self.assertEqual({r["arm"] for r in runs}, {"previous", "candidate", "vanilla"})
        self.assertEqual({r["ref"] for r in runs if r["arm"] == "previous"}, {"v1"})
        self.assertEqual({r["ref"] for r in runs if r["arm"] == "candidate"}, {"v2"})
        # each round holds every feature x arm once, rounds in order
        cells = {(f, a) for f in ("alpha", "beta", "gamma", "delta") for a in ("previous", "candidate", "vanilla")}
        for rnd in (1, 2, 3):
            block = runs[(rnd - 1) * 12:rnd * 12]
            self.assertEqual({r["round"] for r in block}, {rnd})
            self.assertEqual({(r["feature"], r["arm"]) for r in block}, cells)
        self.assertEqual(len({r["id"] for r in runs}), 36)
        # interleaved: not grouped arm by arm
        self.assertNotEqual([r["arm"] for r in runs[:4]], ["previous"] * 4)
        self.assertEqual(plan, self.plan("--tier", "release", "--seed", "7"))
        self.assertNotEqual([r["id"] for r in runs],
                            [r["id"] for r in self.plan("--tier", "release", "--seed", "8")["runs"]])
        # estimate: per round, vanilla 0.5 + 2 sdlc arms x 5.0
        self.assertAlmostEqual(plan["estimate_usd"], 3 * (0.5 + 2 * 5.0), places=6)
        full = self.plan("--tier", "full", "--seed", "7")
        self.assertEqual(len(full["runs"]), 60)
        self.assertTrue(full["judging"])

    def test_plan_names_a_missing_feature_folder_without_a_traceback(self):
        p = self.bench("plan", "--previous", "v1", "--candidate", "v2", "--features-dir", self.tmp + "/nope")
        self.assertEqual(p.returncode, 2)
        self.assertIn("no features", p.stderr)
        self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
