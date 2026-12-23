# Spec (draft for review): two profiles for sdlc — "guided" for a non-programmer, "free-drive" for an expert

Status: draft, 2026-12-22; its six open questions were decided by the user the same day (sections 3 and 4). Sections 2 and 4 are built; section 3 is built as the guided profile, not yet tried with a real non-programmer (see the Built notes). Written after the audit and benchmark of the same date.

## How to read this

Every requirement carries one of three marks:

- **Exists**: the plugin does this today. The evidence says how that was checked.
- **New**: the plugin doesn't do this. The evidence says what was run or read that shows the gap.
- **Assumption**: I believe it is needed but have not checked it. Treat it as a question, not a finding.

Evidence labels:

- **[run]** a script, hook or headless session was run on 2026-12-22 and the result observed.
- **[read]** the file was read; nothing was run.
- **[bench]** from the benchmark: five real fixes from this repo, Sonnet at high effort, two runs per arm, blind-judged.

What was not tested at all, and so limits every claim below: no run with a real non-programmer; no web-app project (the benchmark was this repo, a Python plugin, and a toy Python CLI); no deploy; hosts other than Claude Code.

## 1. Why two profiles

The plugin has one flow, written for a developer who approves plans and picks reviews (PRD §2 names developers and tech leads **[read]**). Two kinds of user fall outside it:

- **A non-programmer** ("vibe coder") can't answer the questions the flow asks. In a headless run, setup stopped 12 times with 15 choices before any work, all technical: integrated or separated layout, where plugin keys go, which secrets store **[run]**. A medium-track feature asked 3 more **[run]**.
- **An expert who drives the session by hand** doesn't start work with `/sdlc:start`, so no feature is active, and almost nothing is enforced: outside an active feature, on Trivial and in advisory mode the verification scripts and most hooks are silent **[run]**. This repo's own owner works this way.

Both want the same thing from the plugin: the protection and the quality gain without the ceremony. The benchmark says which parts carry that gain:

- Naming the awkward inputs (damaged, malformed, empty, repeated) as criteria with tests before writing code. Plain Claude missed those cases in three of four medium-track comparisons; the plugin's plan had listed them **[bench]**.
- The first review round on risky code. On the large security task it found real leaks, and the plugin's two solutions ranked first and fourth of six **[bench]**.
- Review rounds after the first are where the cost goes: about $22 to $24 against plain's $2.66 to $3.97 on that task, and the run's own record says each later round's highs came from the round before's fix **[bench]**.

## 2. Shared requirements (both profiles)

| ID | Requirement | Mark | Evidence |
|---|---|---|---|
| SH-01 | Destructive-command and secret-value guards work from install, before `/sdlc:setup`. | Exists (2026-12-22, ADR 0046) | Before, only the `.env` read guard was active without setup **[run]**. Now the four guard rules load from the plugin when the project has none; `test_guards_from_install` **[run]**. |
| SH-02 | The guards stay on in every mode, advisory included. | Exists (2026-12-22, ADR 0046) | Advisory mode switched every hookify rule off **[run]**; it now runs the four guards and no other rule, same test file **[run]**. |
| SH-03 | The secret-value block covers more than vendor prefixes: a database URL with a password, a JWT or Supabase service key, an AWS secret key, Stripe test and webhook keys, a generic `TOKEN=`/`SECRET=` assignment with a long value. | Exists (2026-12-23) | Each of those passed the rule before in probes **[run]**; each is now a case in `test_guardrails` **[run]**. Measured on 121,889 commands and 10,302 file writes from real sessions: 15 and 4 more blocked, none in this repo's sessions, each one secret-shaped ([report](../../audits/2026-12-23-guard-false-positives.md)) **[run]**. A JWT whose role is `anon` passes, since that key is public. A project that has its own copy of the rule file keeps the old pattern until `/sdlc:upgrade` offers the new file as a merge (the rule files are seeded files, `scaffold.py shipped_files`) **[read]**. |
| SH-04 | A commit that stages a secrets file (`.env*`, `.dev.vars*`) is refused. | Exists (2026-12-22, ADR 0046) | `hooks/secrets_commit.py` refuses a commit that adds one git doesn't track yet; an already-tracked file passes; `test_guards_from_install` **[run]**. A commit made inside a script isn't seen **[read]**. |
| SH-05 | The destructive block also covers `rm -rf` of a named project folder, a bare `git push --force`, database drops and resets, and cloud delete commands; `git reset --hard` and `git clean` ask first. | Exists (2026-12-23, [ADR 0048](../../adr/0048-a-rule-can-ask-and-destroying-data-asks.md), [ADR 0049](../../adr/0049-old-uncommitted-work-asks-before-it-goes.md)) | Database drops and resets and cloud deletes ask first, from install (`sdlc-destructive-data`, `test_guardrails`) **[run]**. `rm -r` of a folder, `git reset --hard` and `git clean -f` ask when they would remove uncommitted work from before the session, and a force push with no branch named is refused on main (`hooks/work_loss.py`, `test_work_loss`) **[run]**. Different from the row as first written: `rm -r` of a named folder asks, and only when such work is in it, because a rule on the words would fire once in 400 commands ([report](../../audits/2026-12-23-guard-false-positives.md)) **[run]**. How often the built guard asks is not measured: the history holds commands, not the files' state. |
| SH-06 | A pass is never recorded without saying what was not run. | Exists (since this rework) | `verify.py` now prints a `no_test_command` note when no suite ran; test `test_no_test_command_is_said_and_still_passes` **[run]**. In the rework worktree, not released. |
| SH-07 | Only the user's own message counts as a reply to a gate. | Exists (since this rework) | A background command's notice fired `UserPromptSubmit` and lifted the review cap (seen in a benchmark run, then reproduced in a headless test) **[run]**; fixed with `tests/test_harness_prompts.py`. In the rework worktree, not released. |
| SH-08 | The security review fires on what the code does (adds an endpoint, a query, an auth check), not only on its path. | Exists (2026-12-23) | `areas.sensitive` matched none of `src/routes/orders.ts`, `auth.ts`, `middleware.ts`, a login route or a schema file **[run]**; `ship.py` required no security report **[read]**. Now `scripts/security_signals.py` reads the added lines for four kinds (endpoint, SQL, auth, shell or eval) and `ship.py` refuses without the report (`test_security_signals`) **[run]**. Measured on the last 300 commits of ten local repos, 946 commits with code: the paths fired on 88, the signals on 105, both on 35 ([report](../../audits/2026-12-23-guard-false-positives.md)) **[run]**. It reads one line at a time by pattern: a route registered in a way no pattern knows is missed, which stays an **Assumption** per stack. |

## 3. Profile A: guided (the non-programmer)

Goal: a person who can describe what they want and can use the product, but can't read code, ships changes that are tested, reviewed where it matters, and can't easily destroy their own work or leak a key.

| ID | Requirement | Mark | Evidence |
|---|---|---|---|
| GD-01 | Setup asks nothing technical. It takes the recommended answer for each choice and lists what it chose once, at the end, in plain words. | New | 12 stops, 15 technical choices, about 5 minutes and $1.63 before any work **[run]**. |
| GD-02 | Every stop is restated as something the user can check by using the product ("open the page, add two items, the total should read 30"), never as a plan to approve. | New | The plan-approval stop asks the user to check that "each criterion is testable from outside" and "nothing extra is in scope" (the stop's own text in a benchmark run) **[run]**. Whether non-programmers can act on product-level checks: **Assumption**. |
| GD-03 | The plugin picks the track, the risk and the reviews itself and never offers "no review" on risky work. | Partly exists | It already sizes the work and runs reviews unasked on L and low-risk M; only a high-risk M lets the user pick none **[read]** (`flow-review.md`, checked against spec 05, which states it wrongly). New: remove the choice on high-risk M in this profile. |
| GD-04 | The failure-mode step runs on every change, whatever its size. | Exists (since this rework) | Added to track S; one run per task ranked first or level-first on four tasks in blind judging, at about the plugin's earlier cost **[bench]**. One run per task only. |
| GD-05 | At most one question per change in the normal case, and none that needs code knowledge. A question the user answers "I don't know" to resolves to the recommended option and is recorded. | New | A medium-track feature asked 3 questions **[run]**. The "I can't answer technical questions, take the recommended option" reply worked in every benchmark plugin run, but the flow treats it as approval of whatever was recommended, including four review rounds **[bench]**. |
| GD-06 | The review cap is hard in this profile: one full review, one closing check, then anything left becomes a ticket the user is told about in plain words. No "one more round" question. | New | With an auto-answer of "take the recommended option", both large runs went to four rounds per change **[bench]**. A non-programmer can't judge whether a fifth finding is worth a round. Risk: a real leak found in round 2 would ship as a ticket; needs a rule for security highs (**Assumption**: block the ship and say so plainly). |
| GD-07 | A change that touches other people's data carries a test that one user can't reach another's data. | New | No spec, rule or script requires one; the multi-tenant conventions exist for go, node and fastapi and not for nextjs or nuxt **[read]**. |
| GD-08 | Before the first production deploy the plugin walks a launch list (two-factor login on the code, hosting and domain accounts; a spending cap; backups with one restore tried; an alert when the site is down; a privacy page) and records each as done or waived. | New | Only single lines exist in the platform notes; accounts and the legal items appear nowhere **[read]**. A deploy gate is instruction text with no code behind it **[read]**, so this is a checklist, not a lock, unless SH-level enforcement is added. |
| GD-09 | The end-of-change message says, in plain words: what changed, how it was tested, what was not tested, and what the user should try by hand. | Partly exists | Every arm's final message listed what was not verified **[bench]**; the plugin's also names branch and commit. New: the "try this by hand" line. One plugin run ended with a trust-anchor notice pending and unmentioned **[run]**. |
| GD-10 | The plugin never leaves work uncommitted or on the default branch. | Exists | Every plugin run ended with a commit on a feature branch and a change record; no plain run committed anything **[bench]**. |

Not in this profile, and why: teaching the user to code (out of scope); choosing a hosting provider (a product decision per user); legal review (the plugin can list the items, not judge them).

Decided by the user, 2026-12-22:

1. **This audience is in scope, built after free-drive.** It goes into the PRD's users; free-drive comes first because its user can check it himself, and this profile needs a session with a real non-programmer.
2. **GD-06: a security high left after the closing check blocks the ship.** The plugin cuts the part of the feature that carries it, ships the rest, and says in plain words what is not there. Other findings become tickets.
3. **The profile is a setup answer.** `/sdlc:setup` asks first, in plain words, who is driving; the answer is stored in config and can be changed.

**Built 2026-12-23 ([ADR 0050](../../adr/0050-the-guided-profile.md), specs 01 SET-FR-067 and 03 SCO-FR-032)** as config `profile: guided`:

- In code, with tests (`test_guided_profile`) **[run]**: the setting and `/sdlc:setup profile`; the brief carrying the rules whole; GD-03's "never no review" (Ship ignores a `no security review` line); GD-06's cap (no further round, no question; a security finding left is cut, read from round 1's security verdict).
- As instruction text only (`skills/orchestrator/references/guided.md`, `skills/setting-up-projects/references/guided.md`, `launch-list.md`) **[read]**: GD-01, GD-02, GD-05, GD-07, GD-08, GD-09. Whether a model follows them and whether a non-programmer can act on them is an **Assumption** until the session with a real one.
- Different from the rows: GD-06's cut rule reads the whole round 1 security verdict, not each finding. GD-08 is a list the agent walks; nothing refuses a deploy.

## 4. Profile B: free-drive (the expert who doesn't use the flow)

Goal: the user works however they like, with plain prompts and no `/sdlc:start`. The plugin stays out of the way until the moments that matter, and at those moments gives the two things the benchmark showed are worth having.

| ID | Requirement | Mark | Evidence |
|---|---|---|---|
| FD-01 | No feature, state file or change file is required to get the protections below. | New | Outside an active feature nothing is enforced **[run]**. |
| FD-02 | Guards from install (SH-01 to SH-05). | New | As above. |
| FD-03 | When the user's prompt asks for a code change, the plugin adds one short instruction to the turn: name the damaged, malformed, empty or repeated inputs this code will meet, and test each before writing the code. Nothing else of the flow. | New | This step is what separated the plugin's code from plain Claude's **[bench]**. The benchmark's "one instruction" arm, which asked for tests first but did not name failure modes, showed no consistent gain over plain and cost more ($0.63 to $1.07 against $0.34 to $0.93 on the four smaller tasks) **[bench]**. That a one-line version carries the gain without the change file around it was measured the same day: plain Claude with that sentence appended (`harness/fd.txt`), two runs on each of the four smaller tasks, had neither medium defect plain Claude had (0 of 8 runs against 3 of 8), at $0.59 to $1.24 a run **[bench]**. Measured on a headless prompt, not as a hook's injection: that the hook can tell a code-changing prompt from another is still an **Assumption**. |
| FD-04 | At `git commit`, a gate runs the project's test command and refuses the commit on a failure, with the output. | New | Bare `git commit` and `git push` are ungated today **[run]**. The hook can see the command: the secrets guard and the commit review already read `git commit` text **[read]** (`knowledge/gotchas/hooks-read-command-text.md`). Slow suites: needs a time limit and a way to say "commit anyway", recorded. |
| FD-05 | At commit, when the diff is risky (touches `areas.sensitive`, or SH-08's triggers), one review runs: one reviewer, one round, findings shown, no fix loop. The user decides what to do with them. | New | Round 1 found real leaks on the security task; later rounds chased their own fixes **[bench]**. The companion `security-guidance` plugin already reviews commits when it is on, but it can be off without `doctor` noticing (it reports "ok" when the flag is on and no log exists) **[run]**. Overlap with that plugin needs deciding. |
| FD-06 | No questions. Anything the flow would ask becomes a line in the commit-time report. | New | Design consequence of FD-01; not evidence-based. |
| FD-07 | `/sdlc:start` still works when the user wants the full flow for one change. | Exists | It is the existing command **[read]**. That the two modes don't trip each other's hooks: **Assumption**. |
| FD-08 | A one-line summary of what the gates did in the session (tests run at commit, reviews run, anything waived) is available on request. | New | No equivalent outside a feature's change file **[read]**. |

**Built 2026-12-22 ([ADR 0047](../../adr/0047-free-drive-is-what-advisory-mode-is.md), spec 06 GRD-FR-037):** FD-01, FD-03, FD-04, FD-05, FD-06 and FD-08, as advisory mode; FD-02 by ADR 0046. Differences from the rows above: FD-03's sentence goes on every prompt the user writes, phrased conditionally, so no prompt is classified; FD-04's gate watches for a passing run of the test command and never runs the tests itself (a hook has 10 seconds); FD-05 asks for the review and holds the commit until a reviewer was dispatched, it doesn't run one. FD-07 (the full flow for one change from a free-drive repo) is unchanged and still an **Assumption**: not tested.

What free-drive deliberately gives up, so you can judge the trade: the change record per feature, the red-first proof per criterion (`verify.py`), drift checking against a plan, the test lock, and the trust anchor. Those are the plugin's audit trail; the benchmark showed no correctness difference from them on these tasks (every arm passed every hidden test and the full suite **[bench]**), but it did not test the cases they exist for, such as an agent weakening a test to pass.

Decided by the user, 2026-12-22:

1. **FD-03 is measured before it is decided.** Measured 2026-12-22 (the FD-03 row): the gain reproduced, so by this decision the instruction is on by default in this profile.
2. **FD-04 refuses the commit, with a way out.** A failing test run refuses `git commit` with the output; an explicit override (such as a WIP prefix on the message) lets it through and is recorded.
3. **Free-drive replaces advisory mode.** One concept, not two: no flow, guards on, the commit gate and one review on a risky diff. Advisory users get stricter behaviour, which the changelog says.

## 5. Order of work I'd suggest, with what each step would cost to check

1. SH-01, SH-02, SH-04 (guards from install, in every mode, no committed secrets file). Unit tests only; no benchmark runs needed.
2. FD-03 measured before anything else in free-drive is built: four small tasks, two runs, blind-judged, about $10 of model spend. If the one-line instruction doesn't reproduce the gain, the profile needs a lighter form of the change file instead.
3. FD-04 and FD-05 (commit-time gate and one review).
4. GD-01, GD-05, GD-06 (setup and the question budget), then one session with a real non-programmer, which no amount of benchmark runs replaces.
5. SH-03, SH-05, SH-08 (wider guards and review triggers), each with its false-positive rate measured on this repo's own command history.

## 6. Where the evidence lives

- Benchmark: [`docs/audits/2026-12-22-quality-benchmark.md`](../../audits/2026-12-22-quality-benchmark.md), with its harness, tasks and every run's numbers beside it.
- The judges' probe scripts and the toy-project audit runs were in a scratch folder and are not kept.
