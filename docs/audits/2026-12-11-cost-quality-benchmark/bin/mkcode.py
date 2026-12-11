"""Blind code-quality packet: final src/ diff of each attempt, shuffled, with process markers scrubbed.

usage: python3 mkcode.py <sum|hmac>
"""
import json
import os
import random
import re
import subprocess
import sys

S = "/private/tmp/claude-501/s/886923923248/scratchpad/bench"
feature = sys.argv[1]
ARMS = {
    "sum": {"sdlc": ["feat-start-3.29.1"] + [f"feat-start-3.29.1-r{i}" for i in range(2, 6)],
            "vanilla": [f"van-sum-r{i}" for i in range(1, 6)],
            "team": [f"team-sum-r{i}" for i in range(1, 6)]},
    "hmac": {"sdlc": ["risk-start-3.29.1"] + [f"risk-start-3.29.1-r{i}" for i in range(2, 6)],
             "vanilla": [f"van-hmac-r{i}" for i in range(1, 6)],
             "team": [f"team-hmac-r{i}" for i in range(1, 6)]},
}[feature]
REQ = {
    "sum": "Add a sum(values: number[]) export that adds every value and throws a RangeError for any non-finite input (NaN or Infinity).",
    "hmac": "Add a verifySignature(payload: string, signature: string, secret: string) export in src/hmac-crypto.ts that checks an HMAC-SHA256 hex signature with a constant-time comparison and returns false on any malformed input.",
}[feature]


def sh(cwd, *a):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=True).stdout


def scrub(t):
    t = re.sub(r"\b(AC|S|M|L|C|F)-?\d{1,3}\b", "", t)          # acceptance-criterion and finding ids
    t = re.sub(r"(?i)\b(acceptance criteri\w*|must never break|change file|test lock|definition of done|sdlc)\b", "", t)
    t = re.sub(r"\b[0-9a-f]{7,40}\b", "<sha>", t)
    return t


runs = [(arm, r) for arm, rs in ARMS.items() for r in rs]
random.Random(f"code3-{feature}").shuffle(runs)
key, body = {}, [f"# Blind code review: {feature}\n", f"Request:\n\n> {REQ}\n",
                 f"{len(runs)} independent attempts on the same starting repo (a tiny TypeScript library exporting add(a, b), "
                 "vitest tests). Each section is that attempt's final diff of src/ and tsconfig.json.\n"]
for i, (arm, r) in enumerate(runs):
    lab = f"#{i + 1:02d}"
    key[lab] = {"arm": arm, "run": r}
    repo = f"{S}/run-{r}"
    first = sh(repo, "git", "rev-list", "--max-parents=0", "HEAD").split()[0]
    setup = sh(repo, "git", "log", "--format=%h", "--grep=merge setup", "-1").strip() or first
    sh(repo, "git", "add", "-N", "src")  # include an unfinished run's uncommitted files
    diff = sh(repo, "git", "diff", setup, "--", "src", "tsconfig.json")
    body.append(f"\n## Attempt {lab}\n\n```diff\n{scrub(diff)}```\n")
os.makedirs(f"{S}/blind", exist_ok=True)
os.makedirs(f"{S}/blind-key", exist_ok=True)
open(f"{S}/blind/code3-{feature}.md", "w").write("\n".join(body))
json.dump(key, open(f"{S}/blind-key/code3-{feature}.json", "w"), indent=1)
txt = "\n".join(body)
print(len(txt), "leaks:", re.findall(r"(?i)sdlc|\bAC-\d|van-|feat-start|risk-start|team-", txt)[:10] or "none")
