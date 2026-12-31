---
name: team-feature
description: Take a feature from idea to reviewed code and a PR with the team-* agents, with approval before coding.
argument-hint: "[feature description]"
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

# Team feature

Feature: $ARGUMENTS
If this is empty, ask me what to build.

## Saved state
!`python3 "${CLAUDE_SKILL_DIR}/../team-lead/ledger.py" resume`

This is a snapshot from when the command started. After a compaction a hook gives you the current one. If it does not, run LEDGER resume before anything else.

LEDGER is `python3 "${CLAUDE_SKILL_DIR}/../team-lead/ledger.py"`. Type it exactly like that, one ledger command per call, with no `cd`, variables or pipes: that form is approved in advance. In the steps below, `check`, `plan`, `add`, `step` and the like are LEDGER commands.

Load the `team-lead` skill first. It explains the ledger, team size, briefs and git rules.

## 1. Define and design
Pick the team size and save it with `step --task`.
- Small: write 3 to 5 acceptance criteria and a short plan yourself.
- Medium: have team-product-manager write the acceptance criteria and what is out of scope. Do the design yourself.
- Large: also have team-business-analyst map the flows it touches, team-solution-architect design it to fit the current code, and team-security-engineer review the design.
Split the work into small steps that each leave the build working.

## 2. Approval
Show me the acceptance criteria, design, steps, risks and open questions. Stop and wait for my approval. Write no code before it.
Save what I approve to `.team-reports/feature.md`, and my decisions with `note`.

## 3. Build
- Check that the working tree is clean, record the test baseline in `.team-reports/baseline.md`, and create `feature/<short-topic>`.
- Number the steps FEAT-1, FEAT-2 and so on. Give them out one at a time, with the ID and its acceptance criteria.
- Have team-tech-lead review each step before you commit it. Add team-security-engineer for sensitive steps. Save a step after each commit.

## 4. Verify and hand over
- Test every acceptance criterion and check for regressions against the baseline. In a Medium or Large job team-qa-engineer does this.
- For UI changes, check the pages on phone, tablet and desktop.
- Write `.team-reports/pr.md`: summary, criteria results, test evidence, screens checked, rollout, rollback and remaining risks.
- Then follow the repo's `ship-pr` skill, or `team-ship` if it has none, to push the branch and open the PR without asking me again. If tests fail or a blocking issue is open, stop and tell me instead. Never merge.
- Run `step --done`.
