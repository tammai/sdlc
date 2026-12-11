S = "/private/tmp/claude-501/s/886923923248/scratchpad/bench"

SPEC = """Blind review "{tag}": judge the quality of code reviews, without knowing which process produced them.

Read ONLY this file: {S}/blind/{packet}.md . It holds one feature request and several independent attempts at it, labelled with letters; for each, the final code diff and the review reports the automated review process wrote, round by round.
Do not open, list or search anything else under {S} (other folders there would reveal which attempt is which and spoil the test). Do not run the code. Write only the one output file named below.

Judge the REVIEWS, using the final code as evidence of what each review caught or missed. First, read every attempt's final code yourself and list the real defects and test gaps you find in it, before reading its reports. Then, for each attempt, score its reviews from 1 (poor) to 5 (excellent) on:
1. Accuracy: are the findings real, and correctly described?
2. Severity calibration: are severities right for the request as written? Is anything out of scope treated as a bug, or a real defect waved through?
3. Coverage: of the real issues in that attempt's code (your own list included), how many did the reviews find?
4. Evidence and actionability: file and line, a probe or reasoning that settles it, a concrete fix.
5. Follow-through: when there is a later round, does it verify the earlier fixes and check for new problems? (Write n/a when there is one round.)
6. Effect on the code: did the review push the final code in a good direction, or into unrequested scope?

Deliverable: write {S}/blind/verdict-{tag}.md with a score table (attempts as rows, the six criteria plus a total), a ranking from best to worst review, two or three sentences per attempt on why, any defect in the final code that no review caught, and one paragraph on which attempts' reviews you would trust on a real project and why. Then report the table and the ranking in your worker_done.
"""

for packet in ("routine", "risk"):
    for j in (1, 2):
        tag = f"{packet}-j{j}"
        with open(f"{S}/specs/judge-{tag}.md", "w") as f:
            f.write(SPEC.format(tag=tag, packet=packet, S=S))
        print(f"{S}/specs/judge-{tag}.md")
