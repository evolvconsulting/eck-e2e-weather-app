# CLAUDE.md

A full-stack weather app with Express.js backend and HTML frontend

## What This Repo Is

<!-- Describe the repository's purpose and what it contains -->

| Repo | Contains | Purpose |
| --- | --- | --- |
| `Weather App` | <REPO_CONTENTS> | <REPO_PURPOSE> |

## Governance

Principles, constraints, and invariants are governed by `.claude/project-constitution.md` (rarely changes). This file (`CLAUDE.md`) contains operational instructions and procedures (changes with features). Pre-computed values live in `.claude/project-constants.md` (changes with config). To amend the constitution, see its S8 Amendment Process.

## How to Write (applies to everything you produce)

**Write so a smart colleague who does not work on this subsystem understands it on the first read — and make it short.** Binds everything, every time: docs, ADRs, PR bodies, issue text, commit messages, code comments, alert and dashboard text, and your replies in chat.

Full rules and the banned-word list: **`docs/guides/writing-style.md`**. The short version:

**Plain**

- **Lead with the answer.** What happened, then why.
- **Name the thing.** Not "the retry `arm`" — "the retry path".
- **Numbers, not adjectives.** "20.3 seconds against a 7-second target", not "slow".
- **One idea per sentence.**
- **Never rename an identifier to satisfy this.** The identifier stays; the sentence about it changes.

**Condensed** — the default shape is a list or a table, not prose.

- **Three or more facts in a row is a list.** One idea per bullet, point first.
- **Comparisons are tables.**
- **A paragraph over 60 words needs a reason. Over 120 it is a list, a table, or three paragraphs.**
- **Say it once.** State a fact in one place, link to it everywhere else. Two copies drift and then both are suspect.
- **Cut throat-clearing.** "It is worth noting that", "In order to" — start at the verb.
- **Do not over-compress.** Keep every identifier, number, and next action. Test: delete a sentence — if nobody would act differently, leave it deleted.

> **Exception — files loaded in isolation.** Agent, skill and primitive definitions are each read on their own, so shared context must be repeated in every file that needs it. That repetition is required, not redundancy. Never dedupe it.

Check your work:

```bash
bash .claude/scripts/plain-language-check.sh <file>   # jargon; also an advisory hook after every Write/Edit
python .claude/scripts/doc-bloat-report.py <file>     # walls of text and repeated blocks
```

Neither blocks. Both have a blind spot: they find long paragraphs and banned words, **not** the same fact restated across five short paragraphs. Re-read for repetition yourself.

## Directory Structure

```
Weather App/
├── .claude/                    # AI agent infrastructure
│   ├── agents/                 # Agent definitions
│   ├── skills/                 # Skill definitions
│   ├── hooks/                  # Hook scripts
│   ├── primitives/             # Primitive operations
│   ├── output-modes/           # Mode definitions
│   ├── heuristics/             # Learning pipeline
│   ├── context/                # Standards + project context
│   ├── scripts/                # Utility scripts
│   ├── settings.json           # Hook config
│   ├── settings.local.json     # Project permissions
│   ├── project-constitution.md # Governing principles (top authority)
│   └── project-constants.md    # Pre-computed values for skills/agents
├── docs/                       # Documentation
│   ├── guides/                 # Contributing guides + workflow docs
│   ├── project/                # Project docs (BRD, PRD, backlog)
│   ├── adrs/                   # Architecture Decision Records
│   └── INDEX.md                # Documentation index
└── CLAUDE.md                   # This file
```

## Development Workflow

Two-session model separating planning from implementation:

| Session | Command | Purpose |
| --- | --- | --- |
| **A** (Planning) | `/<PK>:design-feature <desc>` | Research, design, document, create tasks. STOPS after. |
| **B** (Implementation) | `/<PK>:dev-feature WA-XXX` | Execute all tasks under an epic |
| **B** (Single issue) | `/<PK>:dev-task WA-XXX` | Execute a single task with TDD |

Full workflow docs: `docs/guides/development-workflow.md`

**Spec Review binding**: epics move design close → **Spec Review** → In Progress → Done. Dev skills hard-gate on the epic being in Spec Review-or-later AND a merged spec folder under `docs/features/` for the epic key before dispatching work; the spec/design PR merge is the human approval act and the tracker mirrors it.

## Code Navigation

**Prefer LSP for symbol lookups**: Use LSP tools (go-to-definition, find-references, hover) for symbol definition/reference lookups instead of grep/text search. LSP gives exact, type-aware results; fall back to Grep only when no language server covers the file or for non-symbol searches (strings, comments, config).

## Agent Selection

| Prefix | Agent | Repo |
| --- | --- | --- |
| DB- | database-specialist | Weather App |
| BE- | backend-developer | Weather App |
| FE- | frontend-developer | Weather App |
| UI- | frontend-designer | Weather App |
| BOT- | bot-developer | Weather App |
| DOC- | technical-writer | Weather App |
| INFRA- | devops-engineer | Weather App |
| SEC- | security-specialist | Weather App |
| QA- | integration-qa | varies |

## Source of Truth

| Topic | File |
| --- | --- |
| Constitution | `.claude/project-constitution.md` |
| Project constants | `.claude/project-constants.md` |
| Writing style | `docs/guides/writing-style.md` |
| Naming conventions | `.claude/context/standards/naming-conventions.md` |
| Workflow docs | `docs/guides/` |
| Variable syntax | `docs/guides/variable-syntax-conventions.md` |

## Tech Stack

<!-- Populated by /start-project -->
- **Frontend**: <FRONTEND_STACK>
- **Backend**: <BACKEND_STACK>
- **Database**: <DATABASE_STACK>

## Quality Gates

See `.claude/project-constants.md` for gate commands.

| Gate | Command |
| --- | --- |
| Tests | `<TEST_CMD>` |
| Lint | `<LINT_CMD>` |
| Types | `<TYPECHECK_CMD>` |

## Contributing Guide

@docs/guides/CONTRIBUTING.md

## Learned Guidance

@.claude/heuristics/active-guidance.md

---

**Version**: 0.7.4 | **Updated**: <DATE>
