"""Collect per-run metrics and hidden-test results, then print per-arm statistics.

usage: python3 collect.py            # every run that has finished
"""
import itertools
import json
import os
import re
import shutil
import statistics as st
import subprocess

S = "/private/tmp/claude-501/s/886923923248/scratchpad/bench"
ARMS = {
    ("sum", "sdlc"): ["feat-start-3.29.1"] + [f"feat-start-3.29.1-r{i}" for i in range(2, 6)],
    ("sum", "vanilla"): [f"van-sum-r{i}" for i in range(1, 6)],
    ("sum", "plain+plugin"): ["feat-plain-3.29.1"],
    ("sum", "team"): [f"team-sum-r{i}" for i in range(1, 6)],
    ("hmac", "team"): [f"team-hmac-r{i}" for i in range(1, 6)],
    ("hmac", "sdlc"): ["risk-start-3.29.1"] + [f"risk-start-3.29.1-r{i}" for i in range(2, 6)],
    ("hmac", "vanilla"): [f"van-hmac-r{i}" for i in range(1, 6)],
}
HIDDEN = {"sum": "sum.hidden.test.ts", "hmac": "hmac-crypto.hidden.test.ts"}


def run(cwd, *cmd, timeout=300):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def vitest(cwd, *args):
    out = f"{cwd}/.vitest-result.json"
    run(cwd, "pnpm", "exec", "vitest", "run", *args, "--reporter=json", f"--outputFile={out}")
    try:
        d = json.load(open(out))
    except Exception:
        return 0, 0
    finally:
        if os.path.exists(out):
            os.remove(out)
    return d.get("numPassedTests", 0), d.get("numTotalTests", 0)


def measure(feature, label):
    repo = f"{S}/run-{label}"
    js = f"{S}/out/{label}.json"
    if not os.path.exists(f"{S}/out/{label}.meta") or not os.path.isdir(repo):
        return None
    d = json.load(open(js))
    meta = open(f"{S}/out/{label}.meta").read()
    wall = int(re.search(r"wall=(\d+)", meta).group(1))
    mu = d.get("modelUsage", {})
    r = {
        "label": label,
        "ok": d.get("subtype") == "success" and not d.get("is_error"),
        "cost": d.get("total_cost_usd", 0),
        "wall": wall,
        "turns": d.get("num_turns", 0),
        "out_tokens": sum(u.get("outputTokens", 0) for u in mu.values()),
        "opus_cost": sum(u.get("costUSD", 0) for m, u in mu.items() if "opus" in m),
    }
    own_pass, own_total = vitest(repo)
    r["own_tests"] = own_total
    r["own_green"] = own_total > 0 and own_pass == own_total
    r["typecheck"] = run(repo, "pnpm", "exec", "tsc", "--noEmit")[0] == 0
    dst = f"{repo}/src/{HIDDEN[feature]}"
    shutil.copy(f"{S}/hidden/{HIDDEN[feature]}", dst)
    try:
        hp, ht = vitest(repo, f"src/{HIDDEN[feature]}")
    finally:
        os.remove(dst)
    r["hidden_pass"], r["hidden_total"] = hp, ht
    base = run(repo, "git", "rev-list", "--max-parents=0", "HEAD")[1].split()[0]
    setup = run(repo, "git", "log", "--format=%h", "--grep=merge setup", "-1")[1].strip()
    stat = run(repo, "git", "diff", "--shortstat", setup or base, "HEAD", "--", "src")[1]
    r["src_lines"] = sum(int(x) for x in re.findall(r"(\d+) insertion", stat))
    r["uncommitted"] = bool(run(repo, "git", "status", "--porcelain", "--", "src")[1].strip())
    return r


def perm_p(a, b):
    """Two-sided exact permutation test on the difference of means."""
    if len(a) < 2 or len(b) < 2:
        return None
    obs = abs(st.mean(a) - st.mean(b))
    pool = a + b
    hits = total = 0
    for idx in itertools.combinations(range(len(pool)), len(a)):
        x = [pool[i] for i in idx]
        y = [pool[i] for i in range(len(pool)) if i not in idx]
        total += 1
        hits += abs(st.mean(x) - st.mean(y)) >= obs - 1e-12
    return hits / total


rows = {}
for (feature, arm), labels in ARMS.items():
    for label in labels:
        m = measure(feature, label)
        if m:
            m["feature"], m["arm"] = feature, arm
            rows[label] = m
json.dump(rows, open(f"{S}/results.json", "w"), indent=1)

for feature in ("sum", "hmac"):
    print(f"\n== {feature}")
    for label, m in rows.items():
        if m["feature"] == feature:
            print(f"  {m['arm']:13} {label:24} ${m['cost']:.3f} {m['wall']:4}s turns={m['turns']:3} "
                  f"hidden={m['hidden_pass']}/{m['hidden_total']} own={m['own_tests']}{'' if m['own_green'] else '(RED)'} "
                  f"tsc={'ok' if m['typecheck'] else 'FAIL'} src+{m['src_lines']}{' UNCOMMITTED' if m['uncommitted'] else ''}")
    arms = {}
    for m in rows.values():
        if m["feature"] == feature:
            arms.setdefault(m["arm"], []).append(m)
    for key in ("cost", "wall", "turns", "hidden_rate", "own_tests", "src_lines"):
        line = f"  {key:12}"
        vals = {}
        for arm, ms in arms.items():
            v = [(x["hidden_pass"] / x["hidden_total"] if x["hidden_total"] else 0) if key == "hidden_rate" else x[key] for x in ms]
            vals[arm] = v
            sd = st.stdev(v) if len(v) > 1 else 0
            line += f" | {arm}: mean {st.mean(v):.3f} sd {sd:.3f} med {st.median(v):.3f} (n={len(v)})"
        for a, b in (("sdlc", "vanilla"), ("team", "vanilla"), ("team", "sdlc")):
            if a in vals and b in vals:
                p = perm_p(vals[a], vals[b])
                line += f" | p({a}~{b})={p:.3f}" if p is not None else ""
        print(line)
