# Debts

A debt is the filed record of a known gap, or of deferred work. The rule `roles-findings-are-debts-or-notes` in the global `CLAUDE.md` makes a finding a debt when Claude is likely to hit it in normal work. This folder is the debt store for this repo. Open debts are the files beside this README. `gaps/` is a separate kind: it holds unobserved claims, not debts.

## Shape

One file per debt, named by a slug of 32 characters or fewer. Each file has four parts:

- **What.** The finding, in one or two sentences.
- **Where.** The file, rule, or check the finding sits in.
- **Decision.** The decision that names the finding, by slug plus a short gloss. Never cite it by path. If no decision exists, write `none`.
- **Retire.** What closes the finding, and a runnable test file, in backticks, that shows it closed. Name it like a test file (`test_*.py`, `*_test.py`, `*.test.mjs`, `test_*.mjs`, `test_*.sh`).

An owner ruling a debt holds goes under an H2 `## Ruling` in its file.

A finding becomes a debt only when Claude is likely to hit it in normal work. Any other finding is one file in `docs/notes/`, named by its slug. The old `notes.md` takes deletes only.

## Closing a debt

In the PR that closes the finding, delete the debt file. If a decision names the finding, rewrite that decision in place, so it no longer lists the finding. Git keeps the history.
