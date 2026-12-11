import sys

S = "/private/tmp/claude-501/s/886923923248/scratchpad/bench"
feature = sys.argv[1]
SPEC = """Blind code review "{tag}": judge the quality of several independent implementations of one request, without knowing how each was produced.

Read ONLY {S}/blind/code3-{feature}.md . Do not open, list or search anything else under {S} (other folders would reveal which attempt is which). You may copy an attempt's code into a new folder under /private/tmp/claude-501/s/886923923248/scratchpad/judge-{tag}/ and run it with node to settle a question; write nothing else except the verdict file.

For each attempt, list its real defects and test gaps, then score it from 1 (poor) to 5 (excellent) on:
1. Correctness: does the code do what the request says, on every input it covers?
2. Robustness: edge cases the request implies (types, encodings, empty input, boundaries) handled sensibly.
3. Scope: does exactly what was asked, with no unrequested behaviour that changes results?
4. Test quality: do the tests pin the requested behaviour, with independent expected values, so a plausible regression would fail?
5. Clarity: simple, readable, idiomatic TypeScript; comments only where they help.

Deliverable: write {S}/blind/verdict-{tag}.md with a score table (attempts as rows, the five criteria plus a total out of 25), a ranking from best to worst, one or two sentences per attempt, and the defects you found. Last, a short section: the attempts may come from up to three different ways of working; if you see groups, say which attempts fall in each, what tells them apart, and how confident you are. Report the table, the ranking and the grouping in your worker_done.
"""
for j in (1, 2):
    tag = f"code3-{feature}-j{j}"
    open(f"{S}/specs/judge-{tag}.md", "w").write(SPEC.format(tag=tag, feature=feature, S=S))
    print(f"{S}/specs/judge-{tag}.md")
