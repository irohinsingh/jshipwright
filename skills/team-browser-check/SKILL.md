---
name: team-browser-check
description: Try a page in a real browser on phone, tablet and desktop and look at the screenshots. Use after any UI change, or to reproduce a bug someone sees on screen, in a repo that has no browser-check skill of its own.
---

# Team browser check

If the repo has its own `browser-check` skill, use it to start the app and sign in: read `.claude/skills/browser-check/SKILL.md`. Still check all three sizes below, even if it names fewer.

- Use the browser tool the repo already has, such as Playwright. Do not add a dependency for this; if there is none, say that a person must check the page.
- Run against a local app and a local database only. Make sure the port is serving this project, not another one.
- Keep step scripts and screenshots in a temporary folder, not in the repo.
- Check every changed page at all three sizes:

| Screen | Size | Look for |
|---|---|---|
| Phone | 390 x 844 | sideways scrolling, text under 16 px in inputs, small tap targets, menus and dialogs that do not fit |
| Tablet | 820 x 1180, and 1180 x 820 if the layout changes | awkward in-between layouts, squeezed tables, the menu switching at the wrong width |
| Desktop | 1440 x 900 | over-wide text, empty space, keyboard use and focus |

- At each size, use the page, not only load it: open the menu, submit the form, see the error state.
- Sideways scrolling is a bug: `document.documentElement.scrollWidth > innerWidth` must be false.
- Nothing may depend on hover. Check every language the page has, and that right to left pages mirror.
- Report a pass or fail for each page and size. If a size was not checked, say so.
- Look at the screenshots: "it loaded" is not "it looks right".
- Remove any user or row you created, and stop only the app you started.
