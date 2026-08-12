---
name: wa:git
version: "0.9.2"
description: Git guide. Use for status, branching, committing, pushing, and PR creation. Applies project git conventions.
consumes: [branch-check, commit-format]
disable-model-invocation: true
---

# Git

Interactive guide for git operations in this project. User-invoked only — lifecycle skills run their own git commands inline. Walk the user through what they want to do, applying the conventions below.

## Usage

```
/git
/git status
/git commit "feat: add prefs endpoint"
/git branch feat/WA-42-prefs
/git push
/git pr
/git release    # promote dev to main (see Release below)
```

If no subcommand is given, run `git status` first, report the state as a markdown table for the user to view, and ask the user what they want to do next.

## How to behave

- Run git directly.
- Show the user what you ran and what came back. Brief is better.
- Honor the conventions below. Ask before doing anything destructive, but never, ever force push. If the user wants to force push, tell them no.
- For multi-repo state across the project, use `/git-status` — the multi-repo dashboard. This skill works the current repository.

---

## Project git conventions

### Branches

Branch names follow the `validation:branch-check` primitive:

- Feature: `feat/WA-{N}-{short-description}`
- Fix: `fix/WA-{N}-{short-description}`
- Hotfix: `hotfix/WA-{N}-{short-description}`
- `{short-description}` is lowercase, hyphen-separated, ≤ 40 chars
- Branch from `dev`, not `main`
- Delete feature branches after merge

### Protected branches

- **`main`**: production. Never commit directly **through this skill** — this is a user-invoked convention, not a technical lock; lifecycle skills are exempted above (see this skill's opening line: "User-invoked only — lifecycle skills run their own git commands inline") and `deploy-release` does commit directly to `main` as part of its Stage 2 changelog-commit step. Never force push. Otherwise only updated by promotion from `dev` (see Release below) or by that lifecycle-skill changelog commit.
- **`dev`**: integration. Confirm with the user before committing directly. Never force push.

### Commits

Messages follow the `validation:commit-format` primitive:

- Format: `type(WA-{N}): description` — the issue ID is the scope. Without an issue: `type: description`
- Types: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `style`, `perf`, `ci`, `build`
- Body: brief explanation of why. Push the user here, they should write this. Not an LLM.
- Footer: `Refs: WA-{N}` when an issue key is known (kept even though the ID is in the scope)
- Stage files explicitly by path. Don't use `git add -A` or `git add .`
- Never stage: `.env*` files, anything matching credential patterns, `node_modules/`, build artifacts, etc.
- Never amend a commit. If a pre-commit hook fails, tell the user they need to fix the issue and make a new commit.

### Pushing

- Default: `git push -u origin HEAD` on first push
- For `main` or `dev`, confirm with the user before pushing
- Never force push. If a user asks for a force push, tell them no.
- If a push is rejected as non-fast-forward, surface the divergence and tell the user they need to dive in and fix it.

### Pull requests

- Default base: `dev`. For release PRs, base is `main`.
- Title: Push the user here, make them type it, make them own it.
- Body sections: Push the user here, make them type it, make them own it.

### Release: dev → main

Promotion is owned by `/deploy-promote` — it runs the readiness checks and the merge. Prefer sending the user there. If they want to run it by hand, follow the same strategy contract:

- **Fast-forward** (default): from `main`, run `git merge --ff-only dev` — keeps main an exact pointer to dev. If it fails because main diverged, STOP and help the user investigate why — never force anything.
- **Merge commit** (`--merge` strategy): `git merge --no-ff dev -m "chore: promote dev to main"` — for projects that keep an explicit promotion commit on main.

Either way: working tree clean first, `git pull --ff-only` both branches before merging, push `main` after, and never rebase or force-push `main`.
