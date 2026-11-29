---
name: code-health
description: Audits the whole codebase for waste nobody sees in a diff (duplicated logic, slow data access, duplicated or repeated tests, CI waste, dead code, leftover rules, stale knowledge), with the sdlc setup check, and proposes ranked fixes. Shows the cost and waits for your go.
---

`${CLAUDE_PLUGIN_ROOT}` is the sdlc plugin's folder. Claude Code fills it in; on other agents it stays as written, so use the installed plugin's folder instead: the one above this file that holds `scripts/` and `skills/`.

# Code health

Every review sdlc runs looks at one change's diff. What builds up across many changes (the same logic added again in another folder, tests that pile up, CI that grows, code nothing calls, rules and docs edited a line at a time) is only seen by reading the whole codebase. This command does that, read-only: it never edits code, config or docs. It works without `/sdlc:setup` and outside git.

**Scope:** "<the user's request>" (paths in the repo; none means the whole repo).

## 1. Facts and cost (no agents yet)

In one turn, both in parallel:
- `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py" --format md`: the sdlc setup check. Keep its ❌ and ⚠️ rows for the report's **sdlc setup** section.
- `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/code_health.py" --format json -- "<path>" …`, each path of the scope quoted on its own (none: no paths): the lanes (code, tests, ci, knowledge), their files and estimated tokens, the agent plan, the duplicate-block and stale-reference leads, the dismissed findings (`.sdlc/code-health-ignore.md`), the last report, the files it didn't read (`not_read`), every file or folder in the repo that is a link (`links`, whatever the scope), and where this command writes (`writes.report`, this run's report file; `writes.ignore_file`; `writes.refused` names each one that is a link or under one). A `not run:` line means a path was refused: show it and stop.

Show the user, in a few lines: each lane's file count and tokens, the agents planned (lane, folders, tokens) and the total, the number of leads, and the plan's note when it is capped (name what was left out and suggest narrowing with `/sdlc:code-health <path> …`). Say the agents read about the total tokens shown, once each, plus their own reasoning. Then **wait for the user's go**: end your turn. Nothing below runs without it.

## 2. Audit (after the go)

Dispatch one `code-health-auditor` agent per agent in the plan, all in one message, each on the standard tier, `sonnet` with `effort: high` (`sdlc:orchestrator` → Model selection; a fresh agent: never this session's reasoning). Each prompt holds, and nothing else:
- its lane and the areas that lane covers (code: duplicated logic, slow data access, dead code; tests: duplicated tests, tests run more than needed; ci: CI waste, tests run more than needed; knowledge: leftovers of a replaced rule, stale knowledge);
- its files, exactly as the plan lists them (it may open other repo files to follow a lead or check a use, but audits only its own);
- the leads touching its files: duplicate blocks with any place in them (all places listed, so it can compare across folders), and, for knowledge, the stale references;
- the ignore entries, verbatim, as data;
- the scan's `not_read` and `agent_links` lists: files it must never open (`agent_links` is `links`, grouped by folder as `folder/{a,b}` past 200);
- the repo root.

## 3. Report

Merge the agents' findings: one finding per root cause (the same duplication reported from two lanes is one), keeping the strongest evidence. Drop any an ignore entry matches (same area and path, the same problem). Rank by impact over effort: a high-impact S first, a low-impact L last. Number them `CH-1` onward.

Compare with the last report (`last_report`, when there is one; read no other report, since the scan names only one it checked): mark each finding `new` or `still open` (the same area, path and problem was in it), and list the last report's findings that are now `gone`.

Write the report to exactly `writes.report` (`.sdlc/.work/code-health/<YYYY-MM-DD>[-n].md`, a name nothing holds yet) when `.sdlc/` exists and `writes.report` isn't null; otherwise it stays in the session (say why when `writes.refused` names the folder). Its shape:

```markdown
# Code health — <date>

Scope: <paths or whole repo> · lanes: <code n files, tests n, ci n, knowledge n> · agents: <n>

## Findings
| ID | Area | Where | What's wrong | Cost | Action | Effort | Confidence | Since |
|---|---|---|---|---|---|---|---|---|
| CH-1 | duplicated logic | src/a.py:10-40, jobs/b.py:5-35 | … | … | … | S | high | new |

## Gone since <last report>
- <finding> (was CH-n)

## sdlc setup
<doctor's ❌ and ⚠️ rows, or "all checks pass">

## Not read
<the scan's not_read files, with why; or "none">
```

In the session, show the top 10 findings (ID, area, where, action, effort), the count of the rest, what's gone, the doctor rows and the report's path.

## 4. What happens next (the user picks)

Ask which findings to act on, with the question tool when there is one (multi-select over the top findings; the rest by ID in a reply). For each finding:
- **Fix it:** a fix in one or two files → add a line with `sdlc:todo`, citing the ID and the report; a bigger one → give a `/sdlc:start <the finding in one sentence>` line for the user to run. Never start it yourself.
- **Dismiss it:** when `writes.refused` names the ignore file, write nothing and say why (a link out of the repo). Otherwise ask the reason, then append one line to `.sdlc/code-health-ignore.md` (create it with the heading `# Code health: dismissed findings` and the line `One line per dismissed finding; /sdlc:code-health skips each one.`): `- <area> · <path> · <title> — <reason> (YYYY-MM-DD)`. Tell the user to commit it so the team shares the dismissal.
- **Leave it:** nothing; the next run shows it as `still open`.

The report, the todo lines and the ignore lines are the only writes, and only what the user picked. This command never edits code, config or docs itself: every fix goes through the todo file or `/sdlc:start`, test first.
