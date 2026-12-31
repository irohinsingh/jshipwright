---
name: team-audit
description: Run a business and technical audit of the current repo with the team-* agents. Changes no code. Reads only what changed since the last audit.
argument-hint: "[scope or focus, e.g. payment flow, security only, full]"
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

# Team audit

Scope or focus: $ARGUMENTS
If this is empty, cover the whole repo. "full" means read everything again: use `plan --full`.

## Saved state
!`python3 "${CLAUDE_SKILL_DIR}/../team-lead/ledger.py" resume`

This is a snapshot from when the command started. After a compaction a hook gives you the current one. If it does not, run LEDGER resume before anything else.

LEDGER is `python3 "${CLAUDE_SKILL_DIR}/../team-lead/ledger.py"`. Type it exactly like that, one ledger command per call, with no `cd`, variables or pipes: that form is approved in advance. In the steps below, `check`, `plan`, `add`, `step` and the like are LEDGER commands.

Load the `team-lead` skill first. It explains the ledger, team size, briefs and git rules.
Change no project code.

## 1. Set up
- Read CLAUDE.md, the README and the build files. Identify the stack, modules, and build and test commands.
- If the business context is not documented or in the saved notes, ask me in one message: what the product does, who uses it, compliance needs, and what must not be touched. Continue with stated assumptions if I say to skip. Save the answers with `note`.
- Builds and tests execute the repo's code. Ask me before you run them unless I have said that I trust this repo.
- If allowed, run the build and tests once and save the results to `.team-reports/baseline.md`.

## 2. Plan the reading
- Run `check`, then `plan` with the roles that fit the scope and stack. Start only the roles it lists.
- If it says files are over budget, tell me how many. Raise `--budget` or narrow `--scope` if they matter.

## 3. Review in parallel
Brief each role from its plan: "assessment only, change nothing". When it returns, save its JSON to a file in `.team-reports/`, then `add` it and run `reviewed` with its unread files.
For a rejected finding, look at the code yourself once: fix the quote or drop the finding.

## 4. Check and merge
- Open the cited code for every Critical and High finding. The script proves that the code exists, not that the reasoning is right. Use `set rejected` with a note for what does not hold up.
- Where `add` said "same place as", keep one. If roles disagree, ask team-tech-lead to decide.

## 5. Report
Write `.team-reports/audit.md`. For a whole-repo audit with more than 15 open findings, get sections 4 to 6 from team-product-manager, team-risk-manager and team-delivery-manager. Otherwise write them yourself.
1. Executive summary: health, top 5 issues, recommendation. At most 200 words, non-technical.
2. System overview and business flows
3. Findings from `list`, sorted by severity
4. Business gaps and product suggestions
5. Risk register
6. Roadmap: now, next 30 days, next 90 days
7. Open questions, roles skipped, files not covered, and what was not verified

In chat, give me the summary and the top findings. Save a step. Then stop and ask which IDs I approve for `/team-fix`.
