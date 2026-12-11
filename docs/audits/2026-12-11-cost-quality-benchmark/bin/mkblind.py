"""Build anonymized packets for a blind review of the sdlc review reports.

The key (label -> run) goes to blind-key/, outside the packet folder the judges read.
"""
import glob
import json
import os
import random
import re
import subprocess

S = "/private/tmp/claude-501/s/886923923248/scratchpad/bench"
OUT = f"{S}/blind"
KEY = f"{S}/blind-key"
os.makedirs(OUT, exist_ok=True)
os.makedirs(KEY, exist_ok=True)

SUM_REQ = ("Add a sum(values: number[]) export that adds every value and throws a RangeError "
           "for any non-finite input (NaN or Infinity).")
RISK_REQ = ("Add a verifySignature(payload: string, signature: string, secret: string) export in "
            "src/hmac-crypto.ts that checks an HMAC-SHA256 hex signature with a constant-time "
            "comparison and returns false on any malformed input. Risk: high.")


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True).stdout


def scrub(text):
    # Hide anything that could name the plugin version or the run.
    text = re.sub(r"\b3\.(25|29)\.\d\b", "X.Y.Z", text)
    text = re.sub(r"\b[0-9a-f]{7,40}\b", "<sha>", text)
    text = re.sub(r"run-[\w.-]+", "<run>", text)
    return text


def section(run):
    repo = f"{S}/{run}"
    base = sh(repo, "git", "log", "--format=%h", "--grep=merge setup", "-1").strip()
    diff = sh(repo, "git", "diff", base, "HEAD", "--", "src", "tsconfig.json")
    reports = sorted(glob.glob(f"{repo}/.sdlc/.work/findings/*/*.md"))
    parts = ["### Final code diff (after all review fixes)\n\n```diff\n" + diff + "```\n"]
    for i, f in enumerate(reports, 1):
        kind = "security review" if "security" in os.path.basename(f) else "code review"
        rnd = re.search(r"r(\d)\.md$", f).group(1)
        parts.append(f"### Report {i}: {kind}, round {rnd}\n\n" + open(f).read().strip() + "\n")
    return scrub("\n".join(parts))


rng = random.Random(20261211)
packets = {
    "routine": (SUM_REQ, sorted(glob.glob(f"{S}/run-feat-start-*"))),
    "risk": (RISK_REQ, sorted(glob.glob(f"{S}/run-risk-start-*"))),
}
key = {}
for name, (req, runs) in packets.items():
    runs = [os.path.basename(r) for r in runs]
    rng.shuffle(runs)
    labels = [chr(ord("A") + i) for i in range(len(runs))]
    body = [f"# Blind review packet: {name}\n",
            f"Original request given to each agent:\n\n> {req}\n",
            f"{len(runs)} independent attempts, labelled {', '.join(labels)}. Each went through an "
            "automated review process; below are its final code and its review reports, in order.\n"]
    for lab, run in zip(labels, runs):
        key[f"{name}:{lab}"] = run
        body.append(f"\n## Attempt {lab}\n\n" + section(f"{run}"))
    with open(f"{OUT}/{name}.md", "w") as fh:
        fh.write("\n".join(body))
    print(f"{OUT}/{name}.md", len("\n".join(body)))

json.dump(key, open(f"{KEY}/key.json", "w"), indent=1)
leak = subprocess.run(["grep", "-n", "-E", r"3\.(25|29)|run-feat|run-risk", *glob.glob(f"{OUT}/*.md")],
                      capture_output=True, text=True).stdout
print("leak check:", leak or "none")
