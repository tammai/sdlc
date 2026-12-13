# The `secrets` step

Records where the project's secrets live, so Define can weigh how a change gets them (ADR 0033). Setup asks it after `deploy`; `/sdlc:setup secrets` runs it alone, as the skill's `/sdlc:setup <step>` sentence says. `/sdlc:upgrade` doesn't ask it in a repo set up before.

1. **Ask first** (hard stop), in a dialog of its own, never as a tab beside another step's question: where the secrets
   live, proposed from what the repo shows.

   | Store | Pick it when |
   |---|---|
   | `none` | the project has no secrets yet |
   | `env-file` | a local `.env` (ignored by git), filled by hand |
   | `bitwarden` | Bitwarden Secrets Manager: `bws` in scripts, docs or CI, `bitwarden/sm-action` in a workflow, `BWS_ACCESS_TOKEN` named anywhere |
   | `1password` | `op run`, `op://` references, `1password/load-secrets-action` |
   | `doppler` | `doppler run`, a `doppler.yaml` |
   | `platform` | the deploy target's own store only (Secret Manager, `wrangler secret`, Vercel's variables), with nothing on developer machines |
   | `other` | anything else (Vault, AWS Secrets Manager read locally, sops) |

   Name what you saw in the repo as the reason for the proposal. Never read or print a secret's value to decide. Run `$S secrets --propose <store>` (refused until the deploy step is done) and give the question tool exactly the four `options` it prints, in that order, the first marked Recommended, under the `header` it prints (`Secrets`) as the call's only question: a call that bundles it with another question is denied. a store the plugin has a reference for is then always one click (a run that built its own list dropped `bitwarden`). The user types any other.
2. `$S secrets --store <store>`. A refusal names the allowed stores: ask again. In a repo whose setup is complete (`/sdlc:setup secrets`, the settings menu) it commits on its own branch `sdlc/secrets` and merges it locally itself (`committed`, `merged`); it refuses on a tree with uncommitted changes. Don't make the branch or commit yourself.
3. Say in one line what changes: with a store the plugin has a reference for (`skills/orchestrator/references/secrets/<store>.md`, today `bitwarden`), Define shows its checks on every change; with any other, the choice is only recorded. Setup never installs a CLI, writes a token or rewrites the project's commands: a developer who runs them through the store (`bws run -- <command>`) does so in their own shell.
