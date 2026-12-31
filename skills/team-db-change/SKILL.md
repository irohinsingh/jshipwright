---
name: team-db-change
description: Change a database safely - a new table, column, policy or index, or a one-time data fix. Use for anything that needs a migration or SQL in a repo that has no db-change skill of its own.
---

# Team database change

If the repo has its own `db-change` skill, follow that instead: read `.claude/skills/db-change/SKILL.md`.

The owner applies live SQL. You only write the file and test it locally.

1. The live app must keep working both before and after the change runs, because code and migration rarely go live together. Prefer adding over renaming or dropping. If that is not possible, give the owner the exact order.
2. Use the repo's migration tool and naming. Never edit a migration that is already on the default branch, or a generated file by hand.
3. A new table needs the same protection as its neighbours: row level security, policies, grants, constraints, triggers. Copy a recent migration that has them.
4. A one-time data fix is safe to run twice, runs inside a transaction, and ends with a `select` that shows the result.
5. Apply it to a local, disposable database only. Never reset a local database without asking: it may hold the owner's sample data. Remove only rows you added.
6. Test who is refused as well as who is allowed.
7. Report which file to run, where, whether before or after merging, and what result to expect. Warn clearly if it deletes or rewrites data.
