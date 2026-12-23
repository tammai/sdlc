# Who drives (setup's first question) and the guided profile

Ask this first, in plain words, with the question tool (header `Who drives`):

- **"I describe what I want and try the result. I don't read code."** Guided: `$S profile guided`, mode full. Go on below.
- **"I'm a developer and want the full workflow: plans, tests first, reviews."** Mode full, no profile. Setup goes on as written.
- **"I'm a developer and drive by hand. Keep the guards, stay out of the way."** `$S mode free-drive`, then `references/advisory.md`.

The answer settles the mode: don't ask "full or advisory" again. `/sdlc:setup profile guided|standard` changes it later.

## Guided setup

Ask nothing technical. For every other hard stop take the option you would have recommended and keep a list:

- Layout integrated; plugin keys on this machine; the secrets store and deploy target the stack's platform note recommends; design mode `builtin`; review rounds 2; the default Definition of Done; no plugin trimming; CI added.
- Greenfield stack: choose from what they say they are building, and say it in one line ("a website with accounts and a database: I'll use <stack>, the common choice for that").
- Brownfield: the commands you detected, the audit batches and the AI-config migrations as you would have proposed them.

Still ask, in plain words with what happens either way: what they are building, when the request didn't say; installing a tool on their machine; anything that needs an account or costs money.

At the end, in place of the skill's Report, list once what you chose (for reviews say only that each change is reviewed and its fixes checked once: this profile never asks about another round), one plain line each (what it means for them, not its name), and say they can ask you at any time to see or change any of them (you then run `/sdlc:setup settings` yourself). Then the next step: tell them to describe the first thing they want in their own words. A request like that starts the work, so this message has no command to type.
