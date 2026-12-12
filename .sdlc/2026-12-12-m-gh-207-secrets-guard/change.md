# Ship a guard that keeps local secrets files out of chat

## Why

Issue #207: sdlc records where a project's secrets live (`secrets.store`) but ships no guard that keeps an agent from printing a local secrets file (`.dev.vars`, `.env`, `.env.local`, …) into chat history. Projects hand-roll a `PreToolUse` hook that matches the file's name in the tool input, which misses the commonest leak, a recursive content search that never names the file ("an agent ran `grep -r` from the repo root for an unrelated word; it only stayed safe because the word didn't match"), and blocks harmless commands such as `git check-ignore -v .dev.vars` or `ls -la .dev.vars`. The `Grep` tool, plain `rg` and `git grep` already skip a git-ignored secrets file.

Scope is the issue's Proposal 1–5 and "Limits to state": the plugin ships the guard, it blocks recursive searches and reads that would include a secrets file without naming it, it allows metadata-only commands, a scaffold-seeded rule says how to search, and the docs state that the match is best effort and recommend separate dev and production credentials.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| A plugin hook: `hooks/secrets_guard.py`, called first from `hooks/pretooluse.py`, whose `hooks.json` matcher gains `Read` and `Grep` | a hookify rule seeded by `/sdlc:setup` | a hookify rule is one regex over the command text and can't tell `grep -r --exclude=.env*` from `grep -r`, nor check which files exist; a plugin hook also covers repos set up before this version without an upgrade |
| Holds in every mode and in every repo the plugin runs in, `.sdlc/` or not, like the workbench's read-only guard | full mode only | it protects secrets, not the process; advisory says "hooks stay silent", so the advisory rule and the Hooks page name this exception |
| Silent unless a secrets file exists under what the command searches (the command's directory operands, else its cwd), found by a bounded walk, shallow folders first (depth 6, skipping `.git`, `node_modules` and other dependency/build folders, at most 20,000 entries). A scope the walk can't finish (past either cap) with no secrets file found fails closed: the guard takes a `.env` and a `.dev.vars` to be there, so an `--exclude`/`--include` keeping those names out still passes, and the reason says the scope was too big to check (owner's decision in round 3, restoring round 1's assume-present rule with the larger cap; review r1 C8/S9 had found that the 5,000-entry cap denied every `grep -r` in a mid-sized repo). A deep repo (folders past depth 6) is therefore denied a bare `grep -r .`; a todo is filed to list secrets files through git instead of a walk | blocking every recursive search everywhere | `.claude/rules/hooks.md`: a hook stays silent outside the state it guards; a repo with no secrets file loses nothing to `grep -r` |
| Secrets file: a basename `.env`, `.env.*`, `.env<anything>` or `.dev.vars*`, except one ending `.example` or `.sample` | a configurable list | the issue's list; a config value the agent can edit would relax a guard (recurring defect "repo config relaxes a safety stop") |
| Reads that name a secrets file are blocked only for content readers (`cat`, `head`, `tail`, `less`, `more`, `bat`, `nl`, `tac`, `strings`, `xxd`, `od`, `hexdump`, `grep`/`egrep`/`fgrep`, `rg`, `ag`, `awk`, `sed`, `cut`, `sort`, `diff`, `base64`, PowerShell `Get-Content`/`gc`/`type`/`Select-String`/`sls`, cmd `type`/`findstr`), an input redirect `< .env`, `git show`/`diff`/`blame`/`log`/`cat-file` naming it, and the `Read` and `Grep` tools on its path; every other command that names it is allowed | blocking any command naming it | the issue's point 3: `ls`, `stat`, `test -f`, `git check-ignore`, `cp .env.example .env` or `echo X >> .env` must pass so the guard isn't worked around out of frustration |
| `grep -r` passes when an `--exclude`/`--exclude-from` glob covers every secrets file found; `rg -uu` when a `-g`/`--glob`/`--iglob '!…'` covers them; `find … -exec <reader>` when a `-not -name`/`! -name` covers them or every positive `-name`/`-iname` matches none of them | requiring the exact name | a glob such as `.env*` or `--include=*.py` is how people write it |
| A search operand the guard can't resolve (`"$DIR"`, a substitution) counts as the current folder; a literal operand that doesn't exist is no search, and a glob is expanded (review r1 C9) | allowing an unknown root | `$DIR` may well be the repo root; a false deny costs a rewritten command, a missed one a printed secret |
| A filter is matched on its whole pattern (`-path '*/node_modules/*'` keeps nothing at the root out), on every `-o` branch of a `find` expression but a pruned one, and a positive rg or Grep-tool glob that matches a secrets file denies, since a glob overrides the ignore rules (review r1 S1, C2, C4) | the basename of each pattern | the usual "skip node_modules" filters read as covering `.env` |
| `find … | xargs <reader>` is judged like `find -exec` | `-exec` only | the same read under another spelling (recurring defect "a hook's command matcher misses another spelling") |
| Commands are split with `role_guard.lex`, the shell lexer the read-only guard uses, and `bash -c`/`sh -c`/`zsh -c`/`eval` bodies are checked too | a new regex over the whole command | one lexer for quotes, `;`, `&&`, pipes and substitutions; a quoted `grep -r` in a commit message isn't a command |
| A command-text guard with no state check behind it; its limit is stated, and the defence that holds when it fails is separate dev and production credentials (docs) | a PostToolUse check on the tool's output | once a secret is in the output it is already in chat; nothing after the call can take it back |
| The scaffold-seeded rule is one line in the managed `templates/project/rules/sdlc.md` (always loaded) and the advisory `sdlc.md` | `rules/sensitive.md` | `sensitive.md` loads only for sensitive paths; a search from the repo root touches none of them |

## Acceptance criteria

- **AC-001** In a project with `.dev.vars` (or `.env`) at its root, a Bash call `grep -rn SECRET .`, `grep -R x`, `grep --recursive x .`, `grep -d recurse x .` or `grep -rn x . | head` is denied; `grep -rn x . --exclude=.dev.vars*` (an exclude covering every secrets file found) is allowed.
- **AC-002** In that project, `rg --hidden --no-ignore x`, `rg -uu x`, `rg -uuu x` and `rg --hidden --no-ignore-vcs x` are denied; plain `rg x`, `rg --hidden x` and `rg -uu x -g '!.dev.vars*'` are allowed.
- **AC-003** In that project, `find . -type f -exec grep x {} +`, `find . -exec cat {} \;`, `find . -execdir head {} \;`, `find . -ok strings {} \;` and `find . -type f | xargs grep x` are denied; `find . -name '*.py' -exec grep x {} +` and `find . -type f -not -name '.dev.vars*' -exec cat {} +` are allowed.
- **AC-004** In that project, `cat * .*`, `head -n 50 .*`, `tail .*`, `less .*` and `shopt -s dotglob; cat *` are denied, and so are reads that name the file: `cat .dev.vars`, `head .env.local`, `grep KEY .dev.vars`, `sort < .env`, `bash -c "cat .dev.vars"`, `git show HEAD:.env`, the `Read` tool on `.dev.vars` and the `Grep` tool with `path` `.env`.
- **AC-005** In that project, `ls -la .dev.vars`, `stat .env`, `test -f .dev.vars`, `[ -f .env ]`, `git check-ignore -v .dev.vars`, `cp .env.example .env`, the `Grep` tool with no path, plain `rg x`, `git grep x`, `cat .env.example`, `cat .dev.vars.sample` and the `Read` tool on `.env.example` are allowed.
- **AC-006** The deny reason names the `Grep` tool, `rg` and `git grep` as what to use instead, and is plain ASCII JSON in `permissionDecisionReason`.
- **AC-007** With no secrets file under the search root (none in the project, or only `.env.example`), in a scope the walk finishes (past it the guard fails closed: `## Decisions`), `grep -rn x .` and `cat .*` are allowed; a secrets file in a subfolder (`apps/api/.dev.vars`) still makes `grep -rn x .` from the root denied.
- **AC-008** The guard denies in a repo with no `.sdlc/` and in an advisory repo (`"mode": "advisory"`), and the hook exits 0 with no output on malformed input.
- **AC-009** `hooks/hooks.json` sends `Read` and `Grep` to `pretooluse.py`; a hookify rule with `event: all` still doesn't fire on a `Read` call.
- **AC-010** The rendered `sdlc.md` rule (full and advisory) says to search contents with the `Grep` tool, `rg` or `git grep` and never `grep -r`; `docs/wiki/Hooks.md` lists the guard, says the match is best effort and the hook fails open on its own error, and recommends separate dev and production credentials.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_secrets_guard.py › RecursiveSearch.test_recursive_grep | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_recursive_grep` |
| AC-002 | tests/test_secrets_guard.py › RecursiveSearch.test_ripgrep_without_ignores | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_ripgrep_without_ignores` |
| AC-003 | tests/test_secrets_guard.py › RecursiveSearch.test_find_running_a_reader | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_find_running_a_reader` |
| AC-004 | tests/test_secrets_guard.py › NamedReads.test_dotfile_globs_and_named_reads | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_dotfile_globs_and_named_reads` |
| AC-005 | tests/test_secrets_guard.py › NamedReads.test_metadata_and_examples_allowed | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_metadata_and_examples_allowed` |
| AC-006 | tests/test_secrets_guard.py › RecursiveSearch.test_deny_reason_names_alternatives | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_deny_reason_names_alternatives` |
| AC-007 | tests/test_secrets_guard.py › Scope.test_silent_without_a_secrets_file | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_silent_without_a_secrets_file` |
| AC-008 | tests/test_secrets_guard.py › Scope.test_every_mode_and_fails_open | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_every_mode_and_fails_open` |
| AC-009 | tests/test_secrets_guard.py › Wiring.test_read_and_grep_reach_the_guard_only | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_read_and_grep_reach_the_guard_only` |
| AC-010 | tests/test_secrets_guard.py › Wiring.test_rule_and_docs | `python3 -m unittest discover -s tests -t tests -p test_secrets_guard.py -k test_rule_and_docs` |

## Must never break

- The guard is best effort: a crafted command (an obfuscated spelling, a script that reads the file, a dev server that logs its config) can get past it, and on its own error it allows the call. The docs say so.
- It never denies a command that only checks a secrets file's metadata (`ls`, `stat`, `test -f`, `git check-ignore`) or reads an `*.example`/`*.sample` file.
- `pretooluse.py`'s other guards (read-only, unbranched, recorded tests, Monitor commits) and hookify rules decide exactly as before for the tools they already saw.
- No test prints a real secrets file: the tests write placeholder files in temporary folders.

## Failure modes

- **Untrusted input reaching the parser:** the command text is the agent's; a lexer error (`TooDeep`, a bad quote) means allow, never a crash (fail open, stated).
- **Scale:** the walk that finds secrets files runs on every Bash, Read and Grep call that the text marks as a read; it is bounded (breadth-first, depth 6, dependency folders skipped, 20,000 entries shared by every walk in one call, each folder walked once) and runs only after the text matched a pattern, so ordinary commands pay nothing. Past the cap it fails closed (Decisions).
- **Platforms:** the hook runs wherever the plugin's hooks run (macOS, Linux, Windows Git Bash; PowerShell commands through the same lexer's `ps` dialect). No child processes.

## Out of scope

- A secrets file that is tracked or not git-ignored (`Grep`, `rg` and `git grep` would then read it too): setup's `.gitignore` handles that.
- Interpreters reading the file (`python -c "open('.env')"`, `node -e`), `source .env && env`, a dev server logging its config: the stated limit.
- Glob tool calls (they list names, not contents).
- Review tickets, filed in `.sdlc/todo.md`: a `find` list carried through filter stages (`find | grep -v x | xargs cat`, `$(find …)`, PowerShell `| % { gc $_ }`; S6, N1); `popd`/`cd -` and a `cd` the guard can't resolve from a subfolder (N5); the Grep tool on a secrets file's path is denied even in its names-only output mode (AC-004 asks for that deny; L1); other recursive searchers (`ag -u`, `ugrep -r`, `ack`, `rgrep`; security r2 L2); from security r3: `find` filters after `-exec` or the `,` operator (G5), a false deny of `find -exec sh -c 'ls …'` (G7), PowerShell `;` read like `|` after `gci -r` (G8), a here-doc reader kept for the whole line (G12), `Get-Content -Path:.env` and `rg --unrestricted --unrestricted` (G13).
- Hosts other than Claude Code get the guard only on the tools their hook mapping already sends to `pretooluse.py` (shell commands); their read tools aren't mapped.

## Review

**What fired:** Security (Risk: high, a secrets guard) and Code (Risk: high). The owner chose both (relayed by the coordinator). Plan approval and every later owner decision came through the Orca coordinator: the plan's approval, the trust-anchor acceptances, the Review cap (one more fix round) and the fail-closed walk.

**Round 1.**
- **Security** (`sdlc:code-reviewer`, opus): FAIL S1–S4.
  - S1, high: a path filter judged by its basename, and `-o`/`-prune` ignored.
  - S2, high: PowerShell `.\.env` lost its backslash.
  - S3, medium: wrappers and `bash -lc`.
  - S4, medium: `-F`/`-E` read as `-f`/`-e`.
  - Also mediums and lows S5–S9. S5 was partly fixed by C6; S6 is a ticket.
- **Code** (built-in `/code-review high`), with my ratings: FAIL.
  - High: C1 (= S2), C2 (positive rg/Grep globs override the ignore rules), C3 (`git grep --no-index`), C4 (= S1).
  - Medium: C5–C10 (wrappers, Windows globs and recursion, unresolvable `cd`, the 5,000-entry cap's false denies, missing operands read as the cwd, `sed -i`/`grep -q` denied).
  - Low: C11 (here-docs, `0<`).
- **Fix:** all were fixed test first (`tests/test_secrets_guard_r1.py`). The module was rewritten around one walk, whole-pattern filters, per-dialect word splitting and wrapper stripping.

**Round 2.**
- **Code** (`sdlc:code-reviewer`): PASS.
- **Security:** FAIL on one high, H1: a `**/` or brace glob in the Grep tool or `rg -g`, the same class as C2.
- **Review cap:** the owner chose one more fix round. It added one gitignore-style glob matcher, shared by rg, the Grep tool and negated globs, and fixed M1–M6, L1, N2–N4, N6 and N7 locally (`tests/test_secrets_guard_r2.py`).
- **Owner decision:** fail closed past the walk cap (`## Decisions`).

**Round 3, security:** PASS. H1 is gone in its class. Its medium bugs G1 (git pathspecs from the top), G4 (`grep --color`), G6 and G10 (option letters and values) were fixed test first, along with G15 (the reason's wording) and G14 (AC-007's wording), with no further round (`tests/test_secrets_guard_r3.py`).

**Tickets:** listed in `## Out of scope` and `.sdlc/todo.md`, with the owner's todo to list secrets files through git instead of a walk.

**Drift:** recorded in `## Deviations`. It covers the docs from the stale-docs audit, the module's new functions and the review test files.

**Checks:** every AC was red, then green (`verify.py`). The full suite passes on Python 3.10 (1219 tests, 4 skipped), and `hosts.py check` shows nothing stale.

**Lessons filed:** one recurring defect, "a filter or glob judged by another tool's matching rules".
