# Commands

| Command | Does |
|---|---|
| `/sdlc:start [request]` | Start a feature, or resume the active one if the request is empty (`B<n>`: a named part; `Q-<n>`: an approved queue item, [The closed loop](Big-work-and-autopilot.md#21-the-closed-loop-intake-and-observe)) |
| `/sdlc:intake` | Collect waiting work (open GitHub issues, `todo.md`'s open lines, the newest code-health findings, observe findings) into `<docs>/queue.md`, one row per request, and ask you to approve each (`Approve item`). Opt-in: nothing else needs a queue |
| `/sdlc:observe [feature]` | After you merge a feature: CI, its acceptance tests on the default branch (in a temporary worktree), the deploy's smoke test and the linked issue, with a verdict in `observe.md`; what it finds becomes new queue rows. Reads and reports only |
| `/sdlc:setup [what you're building]` | Set the repo up once (greenfield or brownfield); resumes if interrupted. `/sdlc:setup settings` shows every setting (its value, whether it is the default, a change still waiting for your reply to the trust anchor) and changes one through the subcommands below; `/sdlc:setup design` switches the design mode (builtin or impeccable) and Storybook on or off; `/sdlc:setup deploy` records or changes how the project deploys; `/sdlc:setup secrets` where its secrets live; `/sdlc:setup objects` drafts the domain model's `objects.md` with you and turns it on; `/sdlc:setup review-rounds` sets how many review rounds (2 to 3) run before you decide; `/sdlc:setup review-budget <seconds>` how long Review lets a command run (a longer one shown to you by the trust anchor first); `/sdlc:setup models top=… standard=…` which model each tier runs on; `/sdlc:setup mode full|advisory` and `/sdlc:setup skip security-review|code-review|ui-review|pr` set the mode and the skipped steps (shown to you by the trust anchor before they count); `/sdlc:setup done` sets the Definition of Done every change ticks before Ship; `/sdlc:setup team on|off` turns team mode on or off (role agents run each M or L feature's stages); `/sdlc:setup checks solo|shared` sets a team's checks at once; `/sdlc:setup approval high-risk|ml|always` which plans wait for your approval; `/sdlc:setup guard s-tests|dependencies|lint-config|ui-evidence on|off` the opt-in guards (each relaxation shown by the trust anchor) |
| `/sdlc:upgrade [--dry-run] [--revisit]` | Bring the repo's scaffold up to the installed plugin version |
| `/sdlc:eject` | Remove the plugin's files from the repo, keeping your work |
| `/sdlc:doctor` | Health check of the machine, the plugin and the repo, with a fix for each problem. Changes nothing |
| `/sdlc:code-health [path …]` | Read-only audit of the whole codebase, or the paths named, for what diff reviews never see: duplicated logic, slow data access (N+1), duplicated tests, tests run more than needed, CI waste, dead code, leftovers of a replaced rule, stale knowledge. Runs doctor too, shows the cost and waits for your go, then ranks findings with `path:line` evidence and a proposed fix. You pick what becomes a todo or a `/sdlc:start`, and what to dismiss for good ([Code health](Code-health.md)) |
| `/sdlc:status` | Setup state and version drift, then one line per feature: track, phase, last gate, open questions. Changes nothing |
| `/sdlc:deploy [feature] [environment]` | Deploy on request through the project's own deploy path and runbook, with your go-ahead for every environment not marked routine (production, a DB migration) |
| `/sdlc:prune [--older-than 45d]` | Delete the working files of merged, finished features; keeps the change file and state. Asks first, one commit |
| `/sdlc:context-diet` | Propose turning off plugins and skills this project doesn't need, in `.claude/settings.local.json`, after you approve. Any repo, Claude Code only |
| `/sdlc:review-pr [review-aspects]` | Local pre-PR review of the diff with the right agents for it |
| `/sdlc:code-review` | Review a GitHub PR (needs `gh`) |
| `/sdlc:commit`, `/sdlc:commit-push-pr`, `/sdlc:clean-gone` | Git helpers |
| `/sdlc:revise-claude-md`, `/sdlc:knowledge-audit` | Promote lessons; keep always-loaded context small |
| `/sdlc:hookify` | Turn repeated corrections into rules |
| `/sdlc-extras:ralph-loop`, `/sdlc-extras:cancel-ralph`, `/sdlc-extras:ralph-help` | Optional self-iterating loop for one well-specified task (`sdlc-extras` plugin) |
| `/sdlc-extras:hookify-list`, `/sdlc-extras:hookify-configure`, `/sdlc-extras:hookify-help` | List, toggle and explain hookify rules (`sdlc-extras` plugin) |
