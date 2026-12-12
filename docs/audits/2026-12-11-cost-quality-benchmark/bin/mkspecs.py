import os

S = "/private/tmp/claude-501/s/886923923248/scratchpad/bench"
FEAT = ("/sdlc:start feat: add a sum(values: number[]) export that adds every value "
        "and throws a RangeError for any non-finite input (NaN or Infinity); track M")
RISK = ("/sdlc:start feat: add a verifySignature(payload: string, signature: string, secret: string) "
        "export in src/hmac-crypto.ts that checks an HMAC-SHA256 hex signature with a constant-time "
        "comparison and returns false on any malformed input; Risk: high; track M")

runs = []
for v in ("3.25.0", "3.29.1"):
    for r in ("r2", "r3"):
        runs.append((f"feat-start-{v}-{r}", v, FEAT))
    runs.append((f"risk-start-{v}", v, RISK))

TEMPLATE = """Benchmark run "{L}": measure what one Claude Code session costs when sdlc {v} drives a feature. The user approved running headless claude sessions with permission checks skipped in throwaway repos under {S}.

1. Copy the set-up repo: `cp -R {S}/repo-{v} {S}/run-{L}` (fail if the target exists).
2. Run once (it may take up to 40 minutes; run it in the background and wait for its notification):
   {S}/bin/run.sh {v} {S}/run-{L} {L} '{P}'
   Do not run it a second time, even if it fails; a failure is a result to report.
3. Report, from {S}/out/{L}.json and .meta: subtype, is_error, num_turns, duration_ms, duration_api_ms, total_cost_usd, wall seconds, and per model in modelUsage: inputTokens, outputTokens, cacheReadInputTokens, cacheCreationInputTokens, costUSD. Also the last 600 characters of result.
4. In {S}/run-{L} report: the current branch and head commit, whether the feature exists and its tests pass (run the test command from .sdlc/config.json `commands`), any .sdlc/state/*.md file's Track, Risk and Status, and, if .sdlc/.work/dispatches.jsonl exists, the count of dispatches per agent type and model; the number of review rounds and the review report files in .sdlc/.work/findings/*/ (names only).
Edit nothing except creating {S}/run-{L}. Do not touch <sdlc checkout>. Deliverable: the numbers above in your worker_done report, as a compact list.
"""

for L, v, P in runs:
    path = f"{S}/specs/{L}.md"
    with open(path, "w") as f:
        f.write(TEMPLATE.format(L=L, v=v, S=S, P=P))
    print(path)
