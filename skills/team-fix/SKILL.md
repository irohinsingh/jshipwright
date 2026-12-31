---
name: team-fix
description: Implement approved audit findings on a new branch, with tests, independent review and a PR.
argument-hint: "[finding IDs, e.g. SEC-1 BA-3, or a bug description]"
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

# Team fix

Approved items: $ARGUMENTS

## Saved state
!`python3 "${CLAUDE_SKILL_DIR}/../team-lead/ledger.py" resume`

This is a snapshot from when the command started. After a compaction a hook gives you the current one. If it does not, run LEDGER resume before anything else.

LEDGER is `python3 "${CLAUDE_SKILL_DIR}/../team-lead/ledger.py"`. Type it exactly like that, one ledger command per call, with no `cd`, variables or pipes: that form is approved in advance. In the steps below, `check`, `plan`, `add`, `step` and the like are LEDGER commands.

Load the `team-lead` skill first. It explains the ledger, team size, briefs and git rules.
The IDs come from the ledger. If the list is empty or an ID is missing, stop and ask me. A plain description of a bug also works: confirm it in the code first and show me what you found.

## 1. Plan
- Check that the working tree is clean. If it is not, stop and ask.
- Run `check` and `show` for the IDs. If one is marked changed, look at the code again before you go on. Then `set approved`.
- Show a short plan: team size, change per item, files, tests, compatibility and rollback.
- Wait for my go-ahead if an item is effort L, breaks an API or schema, adds a dependency, deletes or rewrites data, or changes a business rule. Otherwise continue.

## 2. Implement
- Create the branch: `bugfix/<short-topic>`, or `hotfix/` if it is urgent and live, or `chore/` if users will not notice it. Save a step.
- Take one item at a time, with its approved ID, scope and test command.
- For bugs and vulnerabilities, a test must fail before the fix and pass after it.
- Look for the same mistake elsewhere and fix it in the same item, or report it.

## 3. Review each item
- Have team-tech-lead review the diff. Add team-security-engineer if it touches auth, input, data access, secrets or dependencies.
- Fix blocking issues and review again. After 2 failed rounds, stop and bring me the disagreement.
- Commit one item per commit. Then `set fixed` and save a step.

## 4. Verify
- Run the full tests and compare them with `.team-reports/baseline.md`. If there is no baseline, get one from the default branch.
- For UI changes, check the pages on phone, tablet and desktop.

## 5. Hand over
Write `.team-reports/pr.md`: what changed and why, item IDs, test evidence, screens checked, rollout, rollback and remaining risks.
Then follow the repo's `ship-pr` skill, or `team-ship` if it has none, to push the branch and open the PR without asking me again. If tests fail or a blocking issue is open, stop and tell me instead. Never merge.
Tell me what is done, what is not, and what failed. Run `step --done`.
