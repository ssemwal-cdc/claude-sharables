---
id: D91
slug: review-only-mode
kind: decision
status: settled
date: 2026-09-18
---
# Review-only plugins

**Rule.** Remove execute mode from both plugins. Every removed line of prose and code lives on branch `archive/actionable-retired`.
The branch holds one file per source, at the path `actionable-retired/<original path>`. It is read-only reference.
Never install, sync or merge from it.
Keep every state key and every mark key as it is, so a reinstated execute mode reads old logs unchanged.

**Outcome protected.** A reviewer gets a dashboard with no decision controls. A future session can read what was removed, diff it against the live files, and put it back.

**Argument.**

The owner chose this on 2026-09-18, after weighing a second plugin and a stored mode key.
Both kept execute mode alive for somebody. Nobody needs it today.
Dead code that no user can reach is not built, so it goes.

Reinstatement has to stay cheap, and readable without digging through history.
The cut files first sat in a folder at the repo root. They moved to a branch on 2026-12-03.
A branch keeps the files readable and diffable. It adds no folder to the tree.
The shared layout decision, claude-settings decision one-layout-every-repo, says a repo has no history folder.
Nothing on the branch installs or ships. The validator never reads it.
The cut sites in the live files name the branch. Their paths still resolve on it.

The three things a revert cannot fix are the reasons for the three guard rules below.

**Reinstatement recipe.** Two paths.
By hand: read the map with `git show archive/actionable-retired:actionable-retired/README.md`.
Or check the branch out with `git worktree add <dir> archive/actionable-retired`.
Paste each file back at the path the map names. Diff first, because the live file may have moved on.
By git: tag the last `main` commit before the merge as `execute-mode-last`.
Run `git revert -m 1 4b0dff1` on a branch, resolve drift against the tag, and open a pull request.
The superseded records below return to `settled` in that same pull request.

**Guard rules for the removal.**

1. Never rename or delete a state file key. The `actions` array stays, empty on new runs, and is never read. D15, one state file per skill, and D74, adopt config from conflict copy, still apply.
2. Never rename a per-item marks key. D38, never rename a marks key, still applies, even with nothing writing them.
3. Never change what a verdict means. A `clear` stays a recommendation. D63, gate verdicts against publish, still applies.

**What was cut.** Eleven execute-mode decisions folded into D116, the execute-mode rules are retired.
The cut covers both `SKILL.md` files, both step-8 references and both dashboard templates.
It covers four shared blocks, both publish scripts, the validator checks and the test assertions.
The branch README maps each retired file to its original path and lines.

**What stays.** D6, never act without an instruction, stays settled. It is now trivially true and still the right rule if execute mode returns. D29, auto mode, stays. D87, a run closes its tabs, stays.

**Evidence.**

- Surveyed 2026-09-18. Step 8 is one section plus one reference file per plugin. The controls sit in one row renderer, one bar element and one shared block per template.
- Eleven decisions describe execute behaviour only. D116, the execute-mode rules are retired, lists them with a gloss each.
- No gap does now. Both closed 2026-09-24. See F215, the
  amber state seen, and F163, the maintainer's report that the route
  worked.
- Built on branch 2026-09-18. The retired folder held 21 files. Two shared blocks, the measurement script and the float header were not in the original plan. The retired README names each. Merged 2026-09-18 as 4b0dff1. Reinstate with `git revert -m 1 4b0dff1`.
- Moved to a branch on 2026-12-03, at main 932a06438f1a18f889fd8df21d1ee6d7ce5d0f29. The owner ruled at 14:32 CST: "approved as an exception for you".
The same ruling offered "one /archived branch maybe". The session took the branch. The folder is deleted from the tree. The branch holds the same 21 files at the same paths.

**Checks.** `python3 scripts/validate.py`, `python3 scripts/test_skill_code.py`, and `scripts/measure_float.js` by hand.
