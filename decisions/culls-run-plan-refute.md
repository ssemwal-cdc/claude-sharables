---
id: pending
slug: culls-run-plan-refute
kind: decision
status: settled
date: 2026-12-03
---
# Plan and refute every cull

**Rule.** A cull is any removal the session makes in this repo. It covers plugin data fields, code, skill text, checks, scripts, CI steps, records and files. It gets a Plan agent's plan first. A refuter reads that plan before the cull lands. The report to the owner says whether tests are needed.

**Outcome protected.** Nothing a reader or a run depends on is cut by mistake.

**Argument.**

A cull can break a reader or a run that depends on the removed text. A diff shows the lines removed, not who depends on them. A Plan agent lists what goes and what it touches. A refuter tries to break that plan, and looks for a simpler route. A second read catches what the first one misses.

The owner ruled in chat on 2026-12-03 at 13:16 CST. The ruling asks for a plan and a refute first, in general. The owner also asked to be told whether tests are needed.

**Evidence.**

Owner's words, 2026-12-03 13:16 CST, in chat, in full:

> "in general on these cullings i'd want you to make sure you're running through a plan+refute

> and let me know even if any test are needed"

The repo-wide scope is the coordinator's reading of "in general". The owner's words do not name the repo.

- D116, execute-mode rules retired, is the nearest removal record. It records what was removed, not how a cull is planned. So this record is new.

**Checks.** none. No check reads a plan, so the report is the only proof.

Kind: process
Home: CLAUDE.md
