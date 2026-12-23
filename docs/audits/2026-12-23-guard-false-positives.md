# How often would wider guards fire on real work?

- **Date:** 2026-12-23. Answers the open assumption in SH-03 and gives SH-05 its numbers ([profiles draft](../specs/drafts/profiles-guided-and-free-drive.md)).
- **Result:** the wider secret-value rule blocks 15 more of 121,889 shell commands and 4 more of 10,302 file writes, none in this repo's own history. It is built. Of the destructive-command candidates, database and cloud deletes now ask first ([ADR 0048](../adr/0048-a-rule-can-ask-and-destroying-data-asks.md)); the rest stay a decision.

## Method

`2026-12-23-guard-false-positives/extract.py` reads every Claude Code session transcript on one machine (2,641 files; 71 of the project folders are this repo's) and keeps each distinct Bash command and each distinct text written by Write, Edit or MultiEdit. Each pattern is then run over that set the way the rule engine runs it (`re.search`, case ignored).

The set holds private work and is not kept. A match was looked at by its shape only: the variable name, the value's length and character mix. No value was printed.

## Secret values (SH-03)

| | Commands (121,889) | File writes (10,302) |
|---|---|---|
| The rule before | 9 | 6 |
| Blocked in addition by the wider rule | 15 | 4 |
| Of those, from this repo's sessions (18,429 and 761) | 0 | 0 |

What the 19 new matches are:
- 14 commands and 3 writes are a `…_SECRET=` assignment with 29 to 64 random-looking characters, under four names in commands and two in files.
- 1 command is a database URL with a 13-character password and a host that isn't local.
- 1 write is a `whsec_` value.
- Two of the file matches look like fixtures by their names (a signature test's secret, a `whsec_` value that starts `abcdef`). They have the shape of a secret, so the rule can't tell.

Tried and left out:
- A database URL on `localhost` or a compose service named `db`: 1 more command, a local dev password.
- A variable ending `_ID` (`…_ACCESS_KEY_ID`): 2 commands, an identifier and not the secret.
- A token whose payload says `"role":"anon"`: no match in the set, left out because that key is public by design and belongs in client code.

The slowest single match took 10 ms; the whole set took 15 s.

## Destructive commands (SH-05)

| Candidate | Commands | Share | From this repo |
|---|---|---|---|
| Any `rm -r` | 1,474 | 1.21% | 272 |
| `rm -r` of something not under a temp folder and not named like a build output | 293 | 0.24% | 117 |
| `git push --force` in any form | 76 | 0.06% | 24 |
| `git push --force` with no branch named | 0 | 0 | 0 |
| `git reset --hard` | 15 | 0.01% | 3 |
| `git clean -f` | 13 | 0.01% | 4 |
| A database drop, truncate or reset | 66 | 0.05% | 1 |
| A cloud or container delete | 44 | 0.04% | 1 |

These count command text, so a `DROP TABLE` inside a test script's heredoc counts. The rule today blocks 12 commands in the set.

A block on `rm -r` of a named folder would stop the agent about once in 400 commands, in 25 of the projects. That is why it isn't built without a decision on block against ask.

### What was built from this

The database and cloud rows above match words anywhere. Read by shape (the keyword, the first word of its line, whether a heredoc had started), most of the 110 were SQL or prose inside a heredoc, a commit message or a grep.

`sdlc-destructive-data` needs the destroying program to be the command that runs:

| | Commands | Projects | From this repo |
|---|---|---|---|
| Words anywhere (the two rows above) | 110 | 7 and 6 | 2 |
| The rule as built | 29 | 6 | 0 |

The 29: 14 `wrangler` deletes (a D1 database or an R2 object), 7 `gcloud` deletes, 3 `gh repo delete`, 2 `docker volume rm`, 2 `docker compose down -v`, 1 `FLUSHALL` through `docker exec`. Two of them come after a heredoc start in the same command; the rest are plain commands. A first version also matched after a backtick and caught 10 lines of Markdown prose, so that position was dropped.

Checked live, Claude Code 2.1.355 headless: a hook answering `ask` kept the command from running under `default`, `auto` and `bypassPermissions`; with the plugin loaded in an empty folder, `docker volume rm <name>` did not run.

## Security review triggers (SH-08)

`scripts/security_signals.py` was run over the last 300 commits (merges left out) of ten local repos, each commit's own diff: 946 commits that change a code file.

| | Commits |
|---|---|
| A path in `areas.sensitive` or `areas.migrations` (the trigger before) | 88 |
| Added code that registers an endpoint, writes SQL, touches auth or calls a shell | 105 |
| Both | 35 |

So the signals send 70 more commits to a security review, 7% of those with code. Read by the keyword that matched, never the line: most are SQL (`sql` tagged templates, `SELECT`, `conn.execute`), Nuxt and Go handlers, and `child_process` in build scripts. A first version matched `e.get(` and `r.get(` (a dictionary read) as a route and fired on 13 commits of this repo; a route now needs a path string that starts with `/`. Lower-case `select … from` in prose and an outgoing `Authorization` header were dropped too.

## Limits

- The security signals read one added line by pattern: a route registered in a way no pattern knows is missed, and a build script's `child_process` fires.

- One person's machine and stacks. Another team's commands may differ.
- A match's shape was read, not its value: whether each was a live secret is unknown.
- The set has no JWT in a command or a file, so that part of the rule has no false-positive number, only its tests.
