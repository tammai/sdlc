![sdlc, a Claude Code harness for your SDLC: install commands, then the four phases Define (spec first), Build (tests red, then green), Review (reviewers picked from the diff) and Ship + Learn (PR open, CI green, knowledge base updated)](../assets/cover.svg)

**sdlc** is a Claude Code plugin that takes your work from request to an open pull request: sized to fit, proven test-first, reviewed from the diff, and recorded.

```mermaid
flowchart LR
    Y["You describe the work"] --> Z{"Trivial · S · M · L"}
    Z --> D["Define<br/>spec, ACs, tests, tasks"] --> B["Build<br/>tests fail, then pass"] --> R["Review<br/>picked from the diff"] --> S["Ship + Learn<br/>knowledge, commit, PR, CI"] --> PR(["PR open"])
    PR -.->|"your call"| M(["Merge"])
```

## What you get

| | |
|---|---|
| **Sized to fit** | A small fix runs straight through. A feature or project gets a written plan first, and you approve it when the work is high-risk |
| **Same four phases** | Define → Build → Review → Ship + Learn, on every change that alters behaviour (a typo or docs fix is just committed) |
| **Spec-driven Define** | Analyze, write the spec and its acceptance criteria, write a test case for each, then plan the tasks |
| **Test-first proof** | Each acceptance criterion's test is recorded failing before the code and passing after |
| **Reviews from the diff** | Security, code, UI, or none, depending on what changed |
| **A record per change** | One committed file per S, M or L change says why it was made and how it was checked |
| **A knowledge base that keeps up** | Before each ship, Learn distills what the change taught into the project's knowledge |
| **Guardrails** | Hooks warn or block in real time on secrets, focused tests, and force-pushes to main |
| **Any stack** | Uses the commands your repo already runs, per package in a monorepo, and generates CI from them |

## See it run

One request, from `/sdlc:start` to an open pull request (22 seconds):

https://github.com/user-attachments/assets/c82013f0-b7f1-44a0-85d2-9407dfa36334

## Where to go

| You want to… | Read |
|---|---|
| Install and try it | [Install](Install.md) → [Quick start](Quick-start.md) |
| Understand it | [How it works](How-it-works.md) |
| Know what to do in a situation | [Playbook](Playbook.md) |
| Look something up | [Commands](Commands.md) · [Configuration](Configuration.md) · [Where things live](Where-things-live.md) · [Glossary](Glossary.md) |
| Fix something | [Health check](Health-check.md) → [Troubleshooting](Troubleshooting.md) |
| Know why it's built this way | [Design decisions (ADRs)](../adr/README.md) |

Source, issues and releases: [github.com/tammai/sdlc](https://github.com/tammai/sdlc) · [CHANGELOG](../../CHANGELOG.md)
