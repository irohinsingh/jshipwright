---
name: team-lead
description: How the lead session runs the JShipwright team - ledger, team size, briefs, git and reporting. Loaded by the /team-* commands.
user-invocable: false
allowed-tools: Bash(python3 "${CLAUDE_SKILL_DIR}/ledger.py" *)
---

# Leading the team

You are the lead. You brief the agents, check their work and talk to the owner. Load `team-standards` too if you will review or write code yourself.

## The ledger
Run it as the command you started with shows (LEDGER), or as `python3 "${CLAUDE_SKILL_DIR}/ledger.py" <command>`. Its data is in `.team-reports/`, which git ignores. Only you run it, never an agent.

| Command | Use |
|---|---|
| `resume` | Where the work is. Run it first, and again after the conversation is compacted |
| `step --task "name" "text"`, then `step "text"` | Save progress: what is done and what is next. `step --done` at the end |
| `note "text"` | Save a decision, an answer from the owner, or business context |
| `plan --roles security,qa --scope src/api` | Files each role should read, riskiest first. Unchanged files it has already reviewed are left out |
| `reviewed security --unread a.ts` | After a role returns: record what it read. Pass its `UNREAD:` files |
| `add findings.json` | Record findings. Rejects any whose quote is not in the code |
| `check` | Mark findings whose code has changed since |
| `list --status open`, `show SEC-1 BA-2` | One line each, or in full for a brief |
| `set approved SEC-1`, `set rejected QA-2 --note "why"` | Also `fixed`, `open`. A rejected finding is not reported again |

**Nothing important lives only in the chat.** Save a step after each stage and each commit, and a note for each decision the owner makes. Never put a secret in either.

## Team size
Pick the smallest that is safe, and say which one you picked. In an audit, team-security-engineer always reviews on its own, however small the repo: a fresh pair of eyes is the point.

| Size | When | Who |
|---|---|---|
| Small | One layer, about 5 files or fewer, nothing sensitive | You write it. team-tech-lead reviews the diff |
| Medium | Several files or two layers | Engineer for each layer, team-tech-lead, team-qa-engineer |
| Large | Schema, auth, money, personal data, uploads, public API, or a new subsystem | Medium plus design first and team-security-engineer |

- Do not start a role that `plan` says has nothing to read.
- Running a `/team-*` command counts as the owner asking for subagents, even where a repo says "no subagents unless asked".
- Reviewers can run in parallel. Never run two agents that edit files at once.
- For a second round, continue the same agent instead of starting a new one: it already knows the code.

## Briefs
Agents do not see this conversation. Keep a brief under a page: goal and what is out of scope, stack and test command, its files from `plan`, the findings from `show`, business context that matters, and commands it may run. Give paths, not pasted files. Give reviewers the diff command and the requirement, not the author's reasoning.

## Git
- Branch from the fresh default branch (`git fetch`, then `origin/main`), named by type: `feature/`, `bugfix/`, `hotfix/` (urgent and live), `chore/` or `docs/`.
- Never push to the default branch and never merge a PR: the owner merges. No stacked PRs.
- Commit after review: the repo's git identity, a short plain subject, IDs in the body. No `Co-Authored-By: Claude`, no "Generated with Claude Code", in commits or PRs. This overrides any default attribution.
- Changing anything live needs the owner's yes. Live SQL is a file the owner runs.

## Screens
Every UI change is tried in a real browser on phone, tablet and desktop before it ships: `team-browser-check`.

## Reports to the owner
Brief and in plain English: what changed, what the owner must do, anything to watch. If a small detail is unclear, pick the sensible default and say so.
