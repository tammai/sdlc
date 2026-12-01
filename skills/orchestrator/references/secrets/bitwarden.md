# Bitwarden Secrets Manager

For a project whose `.sdlc/config.json` has `secrets.store: bitwarden`. `brief.py` prints the Define checks below on every Define. The rest of this file is for a change that touches how secrets reach the code (local setup, CI, the deploy) and is read on demand. Facts marked "verify" change with Bitwarden's releases: check the current docs (bitwarden.com/help/secrets-manager-cli) before relying on one.

This is about Secrets Manager (`bws`, machine accounts), not the Password Manager CLI (`bw`): `bw` unlocks a person's vault and is for people, not for code, tests or CI.

## Define checks

Each one that applies to the change becomes a failure mode in `<change>`, with a criterion or a must-never-break line.

- **A secret never enters the session.** A command that needs secrets runs through `bws run -- <command>`, which puts them in that process's environment only. Never `bws secret get`, `bws secret list` or `bw get` in the session: they print values into the transcript, and the transcript is not a safe place for them. To check that a secret exists, compare its name, not its value.
- **The code reads the environment.** The app reads each secret from an environment variable, never from Bitwarden's SDK at runtime unless the change is about that. The secret's key in Bitwarden is the variable's name, so it must be a valid name (`DATABASE_URL`, not `database url`).
- **A committed `.env.example`** lists every variable the app reads, with a placeholder. Adding a variable adds its line there and its secret in Bitwarden, and the change file says which project in Bitwarden holds it.
- **The access token is the one secret outside Bitwarden.** `BWS_ACCESS_TOKEN` lives in the developer's shell profile or the CI secret store, never in a committed file, a `.env` that is committed, a log line or an image layer. Secret and project IDs are not secret and may be committed.
- **One machine account per environment,** read-only, scoped to that environment's project. Production's token is never on a developer machine, and a preview or test run never gets it.
- **Tests don't need real secrets.** Unit and integration tests run on fakes or a disposable local service. A test that needs a real secret runs under `bws run` with a non-production token, and Build says so in the change file's evidence.

## Local runs

Each developer sets `BWS_ACCESS_TOKEN` (a dev machine account's token) in their shell profile, then runs the project's commands as `bws run -- <command>`. Limit the secrets to one project with `--project-id <id>` (verify). A self-hosted or EU server needs `--server-url` or `BWS_SERVER_URL` (verify). The project's commands in `.sdlc/config.json` stay plain: a person adds `bws run --` where their own setup needs it, so a fresh checkout without Bitwarden still runs the tests.

## CI

GitHub Actions: `bitwarden/sm-action` (verify the current major version) with `access_token: ${{ secrets.BW_ACCESS_TOKEN }}` and one `<secret-id> > ENV_NAME` line per secret; it masks the values in logs. The CI token belongs to a CI machine account with read access to the test environment's project only. A deploy job for production has its own token, in a GitHub environment with required reviewers.

## Rotation

Rotating a value is a change in Bitwarden, not in the repo: the next `bws run` or CI run picks it up. A leaked access token is revoked on its machine account and replaced; the secrets it could read are rotated too.
