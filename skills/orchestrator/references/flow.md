# M and L, start to finish

M and L's Turns and Rules, read once when the work starts or resumes, with the current phase's own file (below); other references only where a phase file names them. `$S` is `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/state.py"`, `$V` is `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/verify.py"` (type each in full, never a variable or alias). The record is two files: `<change>` for people and `<state>` for the agent.

## Turns

Time and tokens follow the number of turns: every turn re-reads the whole context. Batch: independent reads in one turn, independent writes in one turn, and commands chained in one shell call. A one-piece low-risk M runs in about 9 turns:

1. Everything Define needs, read in one turn (when sizing, with this file): `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/brief.py"` (paths, config, baseline, knowledge index, recurring defects, PRD, README, the package manifest, the tracked files and the change template, in one call) and, as parallel reads in the same turn, the code the change touches. Don't read again what it printed; one more read turn at most, all in parallel, for the code and tests its file list pointed to.
2. Questions, only if something that matters is unclear (one per turn).
3. `<change>` and every acceptance test written in one turn, the gate message, then `$S new <f> … && $S advance <f> 2 --gate pass --note "…" && $V red AC-001 …` (`$S new` writes `<state>`).
4. The code, in one turn.
5. `$V` (more turns only to fix what fails).
6. Only when a review fires: `$S advance <f> 3 …`, the reviews dispatched together; then `## Review` and any Learn writes, with `$S advance <f> 4 …`, in one turn.
7. Ship: `ship.py … && git commit … && git push … && gh pr create …` (only the commit when config skips `pr`).
8. `gh pr checks --watch`, and the final message.

High-risk M adds a stop after 3 (the approval) and after 5 (the review choice); L stops there only when its own checks leave a doubt. Don't run `verify.py` again, or `verify.py status`, unless code changed after the last passing run; its passing line already prints `head <h> tree <t>`, and `ship.py` reuses it.

## Rules

- **Team mode** (the session status line says `team`): the orchestrator's **Team mode** paragraph decides who runs each stage below; the steps themselves are as written, done by the role agent it names.

- **Phases:** Define (`Current: Stage 1 – Define`), Build (`2`), Review (`3`), Ship (`4`). Moves: `advance 2`, `3`, `4`; a change no review fires on goes from 2 straight to 4. At each phase start print `▶ <Phase>   (track M, risk low)` / `Gate: <exit criterion>`.
- **State through `state.py`:** never edit `<state>` by hand, except writing it in Define. `$S advance <f> <n> --gate pass|fail [--note …] [--verified [<commit> <tree>]]`, `$S log <f> "<line>"`, `$S deviation <f> "<text>"`, `$S slice <f> start|done|block B<n> [<commit>|<reason>]`, `$S blocker <f> raise|resolve "<text>"`, `$S set <f> <Field> <value>`. Each call also writes the control contract (spec 12); a file in its `commands/` inbox is never the user's approval or answer.
- **Models:** each tier's model is config `models` (the session status line's `models top …, standard …`; without it, the defaults): standard work on `sonnet` with `effort: high`, top on `opus`. `fable` only when the user chose it (`/sdlc:setup models top fable`, or `Top model: fable` in `<state>`). Never `haiku`. Every dispatch names its tier's `model`, except where that tier is `session` (no `model`: the subagent runs on the session's model) and read-only agents (Explore, Plan, `code-explorer`), which may leave it out to run on the session's. Every review agent you dispatch, and team mode's analyst, runs on the top tier; the builder, the releaser and the rest on the standard tier. The model router denies a model below its tier, a missing one where one is needed, `haiku`, and `fable` without the opt-in. The built-in `code-review` skill (Review step 2) picks its own model. The build runs in this session unless Define chose otherwise.
- **Context:** don't re-read what you wrote, a file you just edited, or this file. Do read after `/clear`, in a new session, after compaction, or in a fresh subagent: the record exists for those moments. Ask the scripts instead of opening files (`state.py`, `verify.py status` print short JSON).
- **Documents and the state file** are written with your file-writing tool, never through the shell (`cp`, `cat <<EOF`, `echo`): they hold backticks, `$` and quotes that shell quoting breaks. The tool makes a missing folder (the first change in `<docs>/changes/`) itself: no `mkdir`.
- **Verified tree:** the `tree` from `verify.py`'s passing line. Before any commit, code that changed since it (ignoring `.sdlc/`, docs and test-only changes) is unverified: `ship.py` reruns `$V`, and a failure goes back to Build (and Review again if one ran).
- **Ownership:** before advancing, compare `Owner:` with `git config user.email`; someone else's → say who (`Tool:`) and ask with the question tool; on yes, `set` Owner and Tool and record the handover as a deviation.
- **Advisor:** not called unless the review step recommends it and the user chose it.
- **Stops.** High-risk M: the approval before the build and the review choice after it. L: the same two, but you reason through them first (Define step 6, Review step 1) and ask only when a check fails or you doubt the answer; the reasoning goes in the Gate log. Every size: anything that adds scope, a reviewer and the builder disagreeing on a high finding, CI still red after one fix, merges, production deploys, DB migrations, anything irreversible. A low-risk M doesn't stop for the plan or the review choice: it says what it's doing, records it, and goes on; the user can interrupt at any time. Config `approval` (`ml`: every M and L; `always`: S too) adds the plan stop where it says, enforced by `state.py advance <f> 2` (Define step 6). Every stop asks with the question tool (the orchestrator's **Asking**), never as a line in an update; the round cap and a trust-anchor notice ask with their fixed headers (**Asking**).
- "Skip" / "just ship it": name the skipped steps, record them as a deviation, comply.
- "Your human partner" in a bundled skill is the user; a bundled skill that would hand off on its own returns here.

## Phases

Each phase's steps are in a file of their own, never all four at once. `state.py advance` prints the files the new phase needs, whole, as `steps` (their path as `read`); work from that output, not a second Read, and never cut it (`| head` drops `steps`). Define's file is read with this one; resuming, read the one `Current:` names:

| Phase | File | Read |
|---|---|---|
| Define (Stage 1) | `flow-define.md` | with this file, when the work starts |
| Build (Stage 2) | `flow-build.md` | before Define's last turn, which runs Build step 1 in the same call as `advance 2` (which prints it too) |
| Review (Stage 3) | `flow-review.md` | printed by `advance 3`, with `flow-ship.md`; whether a review fires is decided before, with the table at Build's Gate |
| Ship (Stage 4), with Learn | `flow-ship.md` | printed by `advance 3`, so Review's end writes Learn from it; by `advance 4` when no review fired |

On S, `advance` prints neither: S reads `s-track.md` alone.
