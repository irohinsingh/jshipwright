# JShipwright

A team of Claude Code agents and skills that is copied into `~/.claude` and used in the owner's other repos. Markdown, plus two Python scripts that use only the standard library.

## Rules
- Commit with the repo's git identity. No `Co-Authored-By: Claude`, no "Generated with Claude Code", in commits or PRs. This overrides any default attribution.
- Branch from fresh `origin/main`, named `feature/`, `bugfix/`, `hotfix/`, `chore/` or `docs/`. Never push to `main`, never merge a PR, no stacked PRs.
- Finished work goes up as a PR without being asked again: follow `skills/team-ship/SKILL.md`.
- Reply briefly in plain English: what changed, what the owner must do, anything to watch.

## Installed copy
`~/.claude` must always match `main`. `install.py` sets git hooks that copy the files over whenever `main` changes in this clone. After the owner merges a PR: `git switch main && git pull --ff-only`, then `python3 install.py --check`. Never edit `~/.claude/agents/team-*` or `~/.claude/skills/team-*` directly.

## Layout
- `agents/team-*.md`: one role per file. Agents see only their brief and the skills listed in their header.
- `skills/team-standards`: loaded into every agent, so each line costs tokens many times. Only what an agent needs.
- `skills/team-lead`: how the lead runs the team, and `ledger.py`, the Evidence Ledger.
- `skills/team-audit`, `team-fix`, `team-feature`, `team-resume`: commands. They share the same header and "Saved state" block; change all four together.
- `skills/team-ship`, `team-db-change`, `team-browser-check`: how-to steps, used when a repo has no skill of its own.
- `docs/demo/`: source of the README demo. `render.mjs` says how to draw it again. What it shows must match what the ledger really prints.
- `install.py`, `.githooks/`: install and auto-update.

## Conventions
- Check: `python3 -m unittest discover -s tests`. A change to `ledger.py` or `install.py` needs a test.
- Python 3.8 or newer, no dependencies.
- Keep it generic. Facts about one project belong in that project's CLAUDE.md, which always wins. No names of private projects.
- Every name starts with `team-`, so nothing clashes with a project's own skills.
- No long dashes or stock phrases.
- Numbers in the README must be measured. Say how.
- After a change, update the README if a command, skill or role changed.
