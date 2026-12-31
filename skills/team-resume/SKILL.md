---
name: team-resume
description: Pick up the team's earlier work in this repo, in a new session or after a break.
argument-hint: "[what to do next, optional]"
disable-model-invocation: true
allowed-tools:
  - Bash(python3 "${CLAUDE_SKILL_DIR}/../team-lead/ledger.py" *)
  - Skill(team-lead)
  - Skill(team-standards)
  - Skill(team-browser-check)
  - Skill(team-db-change)
hooks:
  PostToolUse:
    - hooks:
        - type: command
          command: |
            for d in "$CLAUDE_PROJECT_DIR/.claude" "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"; do
              f="$d/skills/team-lead/ledger.py"
              if [ -f "$f" ]; then python3 "$f" hook; break; fi
            done; true
  UserPromptSubmit:
    - hooks:
        - type: command
          command: |
            for d in "$CLAUDE_PROJECT_DIR/.claude" "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"; do
              f="$d/skills/team-lead/ledger.py"
              if [ -f "$f" ]; then python3 "$f" hook; break; fi
            done; true
---

# Team resume

## Saved state
!`python3 "${CLAUDE_SKILL_DIR}/../team-lead/ledger.py" resume`

This is a snapshot from when the command started. After a compaction a hook gives you the current one. If it does not, run LEDGER resume before anything else.

LEDGER is `python3 "${CLAUDE_SKILL_DIR}/../team-lead/ledger.py"`. Type it exactly like that, one ledger command per call, with no `cd`, variables or pipes: that form is approved in advance. In the steps below, `check`, `plan`, `add`, `step` and the like are LEDGER commands.

Load the `team-lead` skill first. It explains the ledger, team size, briefs and git rules.

1. Compare the saved step with the repo: `git status -sb`, `git log --oneline -5` and `gh pr list`. The repo wins if they differ. Run `check`.
2. Read `.team-reports/feature.md` only if a feature is in progress.
3. Tell me in a few lines: the task, what is done, what is next, and anything that no longer matches.
4. Continue with: $ARGUMENTS. If that is empty, continue the saved task from its next step. An approval I have not given yet is still needed. If there is no task in progress, show the approved and top open findings and ask me.
