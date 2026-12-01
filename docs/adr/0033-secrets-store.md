# ADR 0033: Setup records where a project's secrets live; store references give Define its checks

- **Status:** Accepted, 2026-12-01.
- **Deciders:** Tâm Mai.

## Context

sdlc already guards against secrets in code (the security hook) and says where a secret belongs on each deploy target (the platform references). It said nothing about how secrets reach a developer's machine, the tests or CI, so the agent had no reason to keep them out of its own session: a `bws secret get` or `bw get password` run to check a value prints it into the transcript. Teams use different stores (Bitwarden, 1Password, Doppler, a cloud secret manager, a plain `.env`), so no one store can be part of the plugin.

## Decision

1. **Setup's `secrets` step records the store** as `secrets.store` in `.sdlc/config.json`, from a fixed list: `none`, `env-file`, `bitwarden`, `1password`, `doppler`, `platform` (the deploy target's own store), `other`. It is a hard stop on every new setup, after `deploy`, proposed from what the repo shows. `scaffold.py secrets` writes it, and `/sdlc:setup secrets` runs the step alone. No migration: repos set up before aren't asked on upgrade.
2. **Store knowledge is a plugin reference, one per store:** `skills/orchestrator/references/secrets/<store>.md`, starting with Bitwarden Secrets Manager. `brief.py` prints its `## Define checks` on every Define, the same way as the platform references (ADR 0024). The store must be a plain slug before it names a file, and `scaffold.py` reports any stored value outside the list as `invalid`.
3. **Setup records a choice only.** It never installs a CLI, writes a token or rewrites the project's commands to run through the store. A fresh checkout without the store still runs the tests, and a developer adds `bws run --` (or `op run --`) in their own shell.
4. **Outside the setup step, the stores are optional integrations** (`skills/orchestrator/references/integrations.md`), suggested only when the project uses one.

## Consequences

- A Bitwarden project gets its checks in Define without asking: secrets through `bws run`, never printed into the session, one read-only machine account per environment, and `BWS_ACCESS_TOKEN` as the one secret kept outside Bitwarden. A store without a reference is only recorded, until its reference is written.
- Every new setup asks one more question.
- The checks are instructions, not a guard: nothing stops a `bws secret get` in the session. A hook would need a reliable way to recognise every store's read commands, and a command-text guard can't be made complete ([text guards don't converge](../../knowledge/gotchas/text-guards-dont-converge.md)).
- The plugin, not each project, owns facts that change (CLI flags, the GitHub Action's version). The reference marks them "verify".
