# JShipwright

**A team of 14 AI agents for Claude Code that remembers what it reviewed and has to show its evidence.**

![Animated demo: the ledger ranks files by risk, rejects a finding whose quote is not in the code, reads only the changed file on the next audit, and brings the saved state back after compaction](docs/demo.gif)

[Watch it as a video](docs/demo.mp4). The ledger text in it is real output from a small sample shop.

Most agent collections are prompts. They read the whole repo again on every run, report problems in code that does not exist, and forget everything when the conversation is compacted. JShipwright puts a small script, the **Evidence Ledger**, between the agents and you.

| Problem | What the ledger does |
|---|---|
| Every audit reads everything again | Remembers the git hash of each file each role has reviewed. Next time that role gets only files that changed |
| Agents spend tokens on harmless files | Ranks files by risk and fills a token budget from the top. Tells you what did not fit |
| Made-up findings | Each finding must quote the code. The script looks for the quote and rejects the finding if it is not there |
| The same false alarm again and again | A finding you reject stays rejected |
| Old findings that no longer apply | Re-checks each quote against today's code. Follows it if it moved, flags it if it changed |
| Lost context | Task, next step, decisions and findings are on disk. They are loaded again after compaction and in new sessions |

The script proves that quoted code exists, not that the reasoning about it is right. The lead still opens every Critical and High finding, and a second agent reviews every change.

### Measured

Code each repeat audit has to read, for all ten review roles, 10 commits after the first one. Two private Next.js repos, tokens estimated as bytes / 4, no budget set:

| Repo | First audit | 10 commits later | Saved |
|---|---|---|---|
| About 230 source files | 945k | 447k | 53% |
| About 590 source files | 4,179k | 726k | 83% |

This counts code to read, not the whole bill: prompts, reasoning and answers come on top. By default each role also stops at 60k tokens of code per run.

## Install

Needs git and Python 3.8 or newer. Nothing else to install.

    git clone https://github.com/irohinsingh/jshipwright.git
    cd jshipwright
    python3 install.py

This copies the team to `~/.claude`, so it works in all your repos. From then on it updates itself whenever `main` changes in this clone, for example after `git pull`. Work on other branches is not installed. If you edited an installed file, a copy is kept in `~/.claude/jshipwright-backup`.

| Command | Use |
|---|---|
| `python3 install.py --check` | Is the installed copy up to date? |
| `python3 install.py --project ../my-app` | Install in one project only, to share it with your team |
| `python3 install.py --uninstall` | Remove it |

On Windows use `python`, and Git Bash for the hooks. Windows is not tested yet. Restart Claude Code if the commands do not appear.

## Use

| Command | What it does |
|---|---|
| `/team-audit` | Audits the repo and changes no code. Writes `.team-reports/audit.md` |
| `/team-audit payment flow` | Audits one area |
| `/team-fix SEC-1 BA-3` | Fixes approved findings on a new branch, with tests and review, then opens a PR |
| `/team-feature add CSV export to reports` | Criteria and design, your approval, then build, review and a PR |
| `/team-resume` | Picks up where the team stopped, in any later session |

You can also call one role: "Use team-security-engineer to review my current diff."

## How it saves tokens

- **Only as many agents as the job needs.** Small job: the lead writes it and one agent reviews. Medium: engineers, reviewer and QA. Large or sensitive: design and security review as well.
- **Roles with nothing to read are not started.**
- **Short answers.** Agents return findings as JSON and at most 40 lines of anything else.
- **Small prompts.** Every agent loads one shared rules file. A test keeps it under 4.5 kB.
- **Cheaper models where it is safe.** The two roles that only organise findings run on Sonnet. Add `model: sonnet` to other files in `agents/` to go further.

## How files are ranked

    risk = 4 if the path looks sensitive (auth, payments, uploads, admin, API, migrations ...)
         + min(6, 2 x log2(1 + fix commits) + log2(1 + all commits))    over the last year
         - 3 for UI files, unless the role is frontend

Files that keep breaking tend to break again. The cap stops a file that changes in every release from winning on that alone.

## Rules the team follows

- Branches are `feature/`, `bugfix/`, `hotfix/`, `chore/` or `docs/`, from fresh `origin/main`. No stacked PRs.
- Commits use your git identity and plain subjects, with no AI attribution.
- Finished work goes up as a PR. You merge.
- Every UI change is tried in a browser on phone, tablet and desktop.
- Live data, settings and SQL stay in your hands.
- A repo's own CLAUDE.md and its `ship-pr`, `db-change` and `browser-check` skills win.

## Recommended: let the ledger run without asking

Each command approves the ledger script for its first turn only. To avoid prompts later, add this to `permissions.allow` in `~/.claude/settings.json`, with your own home folder:

    "Bash(python3 \"/Users/you/.claude/skills/team-*/../team-lead/ledger.py\" *)",
    "Bash(python3 \"/Users/you/.claude/skills/team-lead/ledger.py\" *)"

## Recommended: block risky commands

The team is told never to push to `main`, merge or deploy, but instructions are not enforcement. Merge this into `~/.claude/settings.json`:

```json
{
  "permissions": {
    "deny": [
      "Bash(git push origin main*)",
      "Bash(git push --force*)",
      "Bash(gh pr merge *)",
      "Bash(git reset --hard *)",
      "Bash(kubectl apply *)",
      "Bash(kubectl delete *)",
      "Bash(terraform apply *)",
      "Bash(terraform destroy *)"
    ]
  }
}
```

This applies to all your Claude Code sessions. Add your own deploy commands. Unusual command forms can get past pattern rules, so keep branch protection on too.

## Team

- Business: product-manager, business-analyst, compliance-analyst, risk-manager, delivery-manager
- Tech: solution-architect, backend-engineer, frontend-engineer, database-engineer, security-engineer, qa-engineer, devops-sre, performance-engineer, tech-lead

All names start with `team-`, so they do not clash with yours. To change a role, edit its file in `agents/`.

## Where the memory lives

In `.team-reports/` inside each repo you use it on. Git ignores the folder, so it stays on your machine and is not shared. Nothing is sent anywhere by the script. Delete the folder to start fresh.

## The name

A shipwright builds and repairs ships. This one helps you ship code. The J is for Java, and for Juca Stayl, the gaming name of its author, Rohin Singh.

## Licence

[MIT](LICENSE). Free to use, change and share.
