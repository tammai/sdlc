<!-- Read by /sdlc:context-diet and setup's context-diet step (was the trimming-context skill). -->

`${CLAUDE_PLUGIN_ROOT}` is the sdlc plugin's folder. Claude Code fills it in.

# Trimming context

Every main-session call carries the name and description of every enabled skill, agent and command, plus MCP tool definitions. Plugins, claude.ai connectors and skills unrelated to the project pay that on every call. This skill finds them and turns them off **for this project only**, in `.claude/settings.local.json` (which overrides the user's settings key by key and is never committed). It works in any repo, with or without sdlc set up.

**Claude Code only.** On any other agent, say that this reads Claude Code's plugin config and has nothing to trim there, then stop.

## 1. Gather

Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/context_diet.py" --root .`. It prints JSON facts and writes nothing:
- `sources`: each plugin (`enabled`, `set_by`, `tokens`, `items`, `mcp`, `hooks`, `about`, `names`, and `verdict`/`rule` when a rule decided it), each personal skill, command and agent, each claude.ai-synced plugin, the claude.ai-synced skills (one source) and the claude.ai connectors (one source, `mcp` naming them, from Claude Code's own record of those connected).
- `switches`: `disableClaudeAiConnectors`, `syncClaudeAiSkills` and `skillOverrides` as the settings already set them.
- `project`: languages, manifests, dependencies, design files, `sdlc`.
- `local_settings`: whether `.claude/settings.local.json` exists and is ignored by git.
- `problems`: files it couldn't read. Mention them in one line each; they don't stop you.

## 2. Decide, per enabled plugin

- A `verdict` from the script stands:
  - `duplicate`: sdlc is enabled here and bundles that plugin. The standalone copy doubles the hooks, and its same-name skill bypasses sdlc's routing. Turn it off.
  - `keep` or `off`: an LSP whose language is or isn't in the project.
- Every other plugin is your call from `about`, `names` and the project signals. Give one line of reason.
  - **Keep** it when the project uses what it is for (a Figma plugin in a repo with design files or a Figma dependency, Cloudflare tooling with `wrangler.*`).
  - Also **keep** it when it's cheap and broadly useful (`context7`, a code-review or docs helper the user runs anywhere).
  - **Turn it off here** when it's unrelated to this project and costs tokens or ships MCP servers. A plugin with `mcp` costs more than its `tokens`, since tool definitions aren't counted. Say so.
  - When unsure, keep it and say why. A wrong "off" hides a tool the user expected.
- **The claude.ai connectors** (verdict key `claude.ai connectors`): off when nothing in this project needs mail, calendar, docs or chat tools from claude.ai; it turns them all off here (`disableClaudeAiConnectors`). Each connects MCP servers, so it costs more than its `tokens`.
- **The claude.ai skills** (`claude.ai skills`): off when none of them is for this project's work (`syncClaudeAiSkills: false`).
- **A personal skill** (`skill:<name>`): give a verdict only to turn one off here (`skillOverrides`), when it's plainly for other work; a kept one stays in the personal row.
- Keep sdlc in an sdlc repo (`project.sdlc`) or while running setup. If you'd propose turning sdlc itself off, say that the `duplicate` verdicts then no longer hold, and keep those plugins as they are.

## 3. Show

Always show this step once the user asked for the diet, even when nothing would be turned off (say so under the table). A plugin with an `off` or `duplicate` verdict is proposed whatever its `tokens`: an LSP lists no names, so it counts 0, yet it starts a language server in every session.

What the user sees, all printed by the script (below):
- One table: a row per enabled plugin, sorted by tokens, then one row for the plugins already off, a row for the claude.ai connectors and one for the claude.ai skills (each with your verdict, or `report` naming the setting), a row per personal skill turned off, one for the other **personal skills, commands and agents**, and one for **synced plugins** (claude.ai's own: a terminal session doesn't list them, so they count 0; report only).
- The estimated saving per call: the "off" plugins' `tokens`, MCP servers and language servers that stop.
- The change to `.claude/settings.local.json`: each "off" plugin added under `enabledPlugins` as `"<key>": false`, and the settings for the connectors, claude.ai skills and personal skills turned off, every key already there kept, the user's own `true`s included. Never add a `true` yourself, the sdlc plugin's own key included: a session that loaded sdlc with `--plugin-dir` would then load a second, installed copy.

The script prints the table, the saving and the change to the file (the keys it adds; the whole file is its `proposed_settings`, which step 4 writes): write your verdicts with the Write tool to `.sdlc/.work/diet-verdicts.json` (in a repo without `.sdlc/`, a file in your temp or scratch folder instead, never one left in the repo) (`{"<plugin key>": {"verdict": "keep" | "off", "reason": "<one line>"}}`, one entry for each enabled plugin without a script `verdict`, plus `claude.ai connectors`, `claude.ai skills` and `skill:<name>` entries as step 2 says), then run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/context_diet.py" --render .sdlc/.work/diet-verdicts.json`. It refuses, naming them, while a plugin has no verdict. 

Ask with the question tool (Claude Code: `AskUserQuestion`), not as chat text: write the file (all, some, none)? Text written before a question dialog can be hidden behind it, so the table and the proposed change go inside the dialog: the question's own text is the printed `question`, pasted whole, never in an option's `preview` (Claude Code 2.1.346 refuses one) and never retold in your words (a prose summary instead of the table is not this step: 3.30.0, 3.30.1 and 3.31.7 smoke; a hook denies a plugin question without the table until it's asked whole). If the question tool refuses that text, end the message with it and ask as plain text instead.

## 4. Apply, only on approval

1. If `local_settings.ignored` is `false`, offer to add `.claude/settings.local.json` to `.git/info/exclude`, and do that before writing. Never edit the team's `.gitignore` for this, and never stage the file. If the repo isn't a git repo (`null`), just write it.
2. Write the merged file. Re-read it first if it exists, and change only the keys the printed change names (`proposed_settings`).
3. Say that this applies to **new** sessions only, and to run `/context` in a new session for the real numbers. The estimates count listed names and descriptions only.

Never edit `~/.claude/settings.json`, move or delete personal skills, or touch synced plugins unless the user explicitly asks for that.
