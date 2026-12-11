"""bench.py judge: normalised pairwise packets, seeded A/B order, two judges, Cohen's kappa and the sign test (AC-009)."""
import json
import os
import re

from bench_helpers import BenchCase, git

from bench import judge

# A stand-in judge: logs argv and the prompt it read on stdin, then picks the attempt holding the marker QUALITY.
# FAKE_MODE: ok (default), garbage (a reply that is not the JSON asked for).
FAKE_JUDGE = r'''
import json, os, re, sys
prompt = sys.stdin.read()
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": args, "prompt": prompt, "cwd": os.getcwd()}) + "\n")
if os.environ.get("FAKE_MODE") == "garbage":
    text = "I cannot decide."
else:
    a = prompt.split("=== Attempt A ===", 1)[1].split("=== Attempt B ===", 1)[0]
    text = "Verdict: " + json.dumps({"winner": "A" if "QUALITY" in a else "B", "reason": "better tests"})
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": text,
                  "session_id": "s", "total_cost_usd": 0.01}))
'''

BASE = {"README.md": "# alpha\n", "src/sum.ts": "export function sum(xs: number[]) {\n  return 0;\n}\n"}

CANDIDATE = {
    "src/sum.ts": ('// AC-001: sum handles the empty list (R1-C3 fix, round 2)\n'
                   'export function sum(xs: number[]) {\n'
                   '  const QUALITY = "keep // this";  /* H1: sdlc candidate */\n'
                   '  return xs.reduce((a, b) => a + b, 0);\n'
                   '}\n'),
    "src/sum.review.test.ts": ('import { sum } from "./sum";\n'
                               '// r2 test from the candidate run, feature 2026-12-11-m-sum\n'
                               'test("AC-012 sums", () => expect(sum([1, 2])).toBe(3));\n'),
    "notes.py": '# sdlc notes\nx = "# kept"  # dropped\n',
    ".sdlc/2026-12-11-m-sum/change.md": "# AC-001\n",
    "CLAUDE.md": "sdlc\n",
    "pnpm-lock.yaml": "lockfileVersion: 9\n",
}
CANDIDATE_UNCOMMITTED = {"src/index.ts": 'export { sum } from "./sum";\n'}
CANDIDATE_UNTRACKED = {"src/extra.spec.ts": 'import { sum } from "./sum.review.test";\ntest("x", () => {});\n'}

PREVIOUS = {
    "src/sum.ts": ("/* previous vanilla run */\nexport function sum(xs: number[]) {\n"
                   "  let t = 0; for (const x of xs) t += x; return t;\n}\n"),
    "src/sum.test.ts": 'import { sum } from "./sum";\ntest("sums", () => expect(sum([2])).toBe(2));\n',
}

LEAKS = [r"AC-\d", r"R1-C3", r"\bH1\b", r"round 2", r"\br2\b", r"2026-12-11-m-sum", r"\bsdlc\b", r"\bvanilla\b",
         r"\bcandidate\b", r"\bprevious\b", r"review\.test", r"\.sdlc/", r"CLAUDE\.md", r"pnpm-lock", r"dropped",
         r"extra\.spec", r"sum\.test"]


def write(root, files):
    for rel, text in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)


class BenchJudgeTest(BenchCase):

    def setUp(self):
        super().setUp()
        self.judge_fake = os.path.join(self.tmp, "fake_judge.py")
        with open(self.judge_fake, "w", encoding="utf-8") as f:
            f.write(FAKE_JUDGE)
        os.makedirs(self.out)

    def make_run(self, feature, arm, rnd, outcome="finished"):
        """A run's repo as the runner leaves it: a base commit, then the arm's work (committed, and for the
        candidate, uncommitted and untracked too), and its line in runs.jsonl."""
        rid = f"{feature}.{arm}.r{rnd}"
        repo = os.path.join(self.out, "runs", rid, "repo")
        os.makedirs(repo)
        git(repo, "init", "-q")
        write(repo, BASE)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "seeded repo")
        base = git(repo, "rev-parse", "HEAD")
        write(repo, CANDIDATE if arm == "candidate" else PREVIOUS)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "work")
        if arm == "candidate":
            write(repo, CANDIDATE_UNCOMMITTED)
            git(repo, "add", "-N", "src/index.ts")
            write(repo, CANDIDATE_UNTRACKED)
        rec = {"id": rid, "feature": feature, "arm": arm, "ref": "v2" if arm == "candidate" else "v1",
               "round": rnd, "repo": repo, "base": base, "outcome": outcome, "outcome_detail": None, "cost": 1.0}
        with open(os.path.join(self.out, "runs.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        return rec

    def run_judge(self, *extra, mode="ok"):
        return self.bench("judge", "--out", self.out, "--claude", self.judge_fake, "--features-dir", self.features,
                          *extra, mode=mode)

    def judgments(self):
        p = os.path.join(self.out, "judgments.jsonl")
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def test_pairwise_packets_normalised_and_kappa_gate(self):
        # a seed under which the three pairs don't all put the candidate on the same side
        seed = next(s for s in range(100)
                    if len({judge.ab_order(s, f"alpha.r{r}")[0] for r in (1, 2, 3)}) == 2)
        for rnd in (1, 2, 3):
            self.make_run("alpha", "candidate", rnd)
            self.make_run("alpha", "previous", rnd)
            self.make_run("alpha", "vanilla", rnd)
        p = self.run_judge("--yes", "--seed", str(seed))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        calls = self.calls()
        self.assertEqual(len(calls), 6)  # 3 pairs x 2 judges; vanilla is not judged
        self.assertEqual(sorted(c["argv"][c["argv"].index("--model") + 1] for c in calls), ["opus"] * 3 + ["sonnet"] * 3)
        for c in calls:
            self.assertIn("-p", c["argv"])
            self.assertEqual(c["argv"][c["argv"].index("--output-format") + 1], "json")
            self.assertNotIn("--plugin-dir", c["argv"])
            prompt = c["prompt"]
            self.assertIn("Add alpha.", prompt)  # the request
            self.assertIn('"winner"', prompt)
            for leak in LEAKS:
                self.assertIsNone(re.search(leak, prompt, re.I), f"{leak} left in the packet:\n{prompt}")
            # test files renamed in sorted order, the import of a renamed test updated; strings kept
            self.assertIn("src/test_1.ts", prompt)
            self.assertIn("src/test_2.ts", prompt)
            self.assertIn('from "./test_2"', prompt)
            self.assertIn('"keep // this"', prompt)
            self.assertIn('x = "# kept"', prompt)
            self.assertIn("src/index.ts", prompt)  # uncommitted work is judged too
            self.assertIn("reduce", prompt)
            self.assertIn("for (const x of xs)", prompt)

        rows = self.judgments()
        self.assertEqual(len(rows), 6)
        for r in rows:
            a, b = judge.ab_order(seed, r["pair"])
            self.assertEqual((r["a"], r["b"]), (a, b))  # recorded, and the same as the seed gives
            self.assertEqual(r["winner_arm"], "candidate")  # "A"/"B" mapped back whichever side it was on
        self.assertEqual({r["winner"] for r in rows}, {"A", "B"})
        self.assertEqual(judge.ab_order(seed, "alpha.r1"), judge.ab_order(seed, "alpha.r1"))

        s = judge.summarise(rows)
        self.assertEqual(s["pairs"], 3)
        self.assertEqual(s["per_judge"], {"opus": {"candidate_wins": 3, "previous_wins": 0},
                                          "sonnet": {"candidate_wins": 3, "previous_wins": 0}})
        self.assertEqual(s["kappa"], 1.0)
        self.assertAlmostEqual(s["sign_test_p"], 0.25)
        self.assertEqual(s["call"], "no call")  # 3 agreeing pairs can't reach p < 0.05

        # kappa gate: the judges agree on 7 candidate wins (p = 0.016) but not beyond chance (kappa 0): no call
        def rows_for(opus, sonnet):
            out = []
            for i, (o, so) in enumerate(zip(opus, sonnet)):
                for jname, w in (("opus", o), ("sonnet", so)):
                    out.append({"pair": f"f.r{i}", "judge": jname, "winner": "A",
                                "winner_arm": "candidate" if w == "C" else "previous"})
            return out
        s = judge.summarise(rows_for("CCCCCCCCCC", "CCCCCCCPPP"))
        self.assertAlmostEqual(s["kappa"], 0.0)
        self.assertAlmostEqual(s["sign_test_p"], 2 / 128)
        self.assertEqual(s["call"], "no call")
        # kappa 0.615 and 8 of 9 agreed pairs to the candidate (p = 0.039): a call
        s = judge.summarise(rows_for("CCCCCCCCPP", "CCCCCCCCPC"))
        self.assertAlmostEqual(s["kappa"], 0.16 / 0.26)
        self.assertAlmostEqual(s["sign_test_p"], 20 / 512)
        self.assertEqual(s["call"], "candidate better")
        s = judge.summarise(rows_for("PPPPPPPPCC", "PPPPPPPPCP"))
        self.assertEqual(s["call"], "previous better")
        self.assertEqual(judge.summarise([])["call"], "no call")

    def test_judge_needs_yes_counts_skips_and_resumes(self):
        for rnd in (1, 2):
            self.make_run("alpha", "candidate", rnd)
        self.make_run("alpha", "previous", 1)
        self.make_run("alpha", "previous", 2, outcome="stopped")
        self.make_run("beta", "candidate", 1)
        self.make_run("beta", "previous", 1)
        p = self.run_judge()
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("4 judge calls", p.stdout)
        self.assertIn("--yes", p.stdout)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.judgments(), [])

        p = self.run_judge("--yes")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(self.calls()), 4)
        s = judge.summarise(self.judgments())
        self.assertEqual((s["pairs"], s["skipped"]), (2, 1))

        p = self.run_judge("--yes")  # everything recorded: nothing asked again
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(self.calls()), 4)
        path = os.path.join(self.out, "judgments.jsonl")
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        with open(path, "w", encoding="utf-8") as f:  # lose one judgment, as a killed run would
            f.writelines(l for l in lines if not ('"beta.r1"' in l and '"sonnet"' in l))
        p = self.run_judge("--yes")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(self.calls()), 5)
        self.assertEqual(judge.summarise(self.judgments())["skipped"], 1)

    def test_an_unreadable_verdict_is_recorded_and_asked_again(self):
        self.make_run("alpha", "candidate", 1)
        self.make_run("alpha", "previous", 1)
        p = self.run_judge("--yes", "--judges", "opus", mode="garbage")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual([r["winner"] for r in self.judgments()], [None])
        self.assertEqual(judge.summarise(self.judgments())["pairs"], 0)
        p = self.run_judge("--yes", "--judges", "opus")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual(judge.summarise(self.judgments())["per_judge"]["opus"]["candidate_wins"], 1)

    def test_normalise_strips_comments_outside_strings(self):
        self.assertEqual(judge.strip_comments('a = "x // y"; // c\n/* b\n c */b = 1;\n', "ts"),
                         'a = "x // y";\nb = 1;\n')
        self.assertEqual(judge.strip_comments("s = '# no'  # yes\n# whole line\nt = 2\n", "py"), "s = '# no'\nt = 2\n")
        self.assertEqual(judge.scrub("Fixes AC-012 and R2-M1 in round 3 (r3) of 2026-12-11-m-sum, sdlc's Vanilla"),
                         "Fixes  and  in  () of , 's ")

    def test_missing_run_area_is_a_bench_error(self):
        p = self.run_judge("--yes")
        self.assertEqual(p.returncode, 2)
        self.assertIn("bench: ", p.stderr)
        self.assertNotIn("Traceback", p.stderr)
