---
name: team-ship
description: Check, commit, push and open a pull request the way the owner works. Use when a change by the team is finished, or when asked to commit, push or raise a PR in a repo that has no ship-pr skill of its own.
---

# Team ship

If the repo has its own `ship-pr` skill, follow that instead. Only the lead session ships, never an agent.

1. Check `gh pr list`. If this branch's PR is still open, add to it. If it is merged, start a new branch from the fresh default branch.
2. If the repo keeps a changelog or an app version, update it once per branch, the way earlier PRs did.
3. Run the repo's full check command (see its CLAUDE.md, README or CI file). Fix failures. Never skip or weaken a test. If something failed before this work too, say so in the PR.
4. `git add` the changed files by name, never `-A`. No `.env*`, screenshots or `.team-reports/`.
5. Commit with the repo's git identity and a short plain subject that says what changes. Put finding or step IDs in the body. No Claude attribution of any kind.
6. `git push -u origin <branch>`, then `gh pr create --base <default branch> --body-file .team-reports/pr.md`. The body says in plain English what changes for users, any step before or after merging, what was checked, and how to roll back. No "Generated with" line.
7. If the repo has CI, wait for it with `gh pr checks <number> --watch` in the background. On failure read `gh run view <id> --log-failed | tail -60` and fix the cause.
8. Tell the owner: the PR link, what they must do and in which order (run SQL, add a secret, merge), and anything to watch. Do not merge it.

If there is no GitHub remote or `gh` is not signed in, commit locally and say what is left to do.
