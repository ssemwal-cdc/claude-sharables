---
id: pending
slug: culls-run-plan-refute
kind: decision
status: settled
date: 2026-12-03
---
# Plan and refute every cull

**Rule.** A cull removes data fields, code, skill text, checks or files from the plugins. It gets a Plan agent's plan first. A refuter reads that plan before the cull lands. The report to the owner names the tests needed, or says none are.

**Outcome protected.** Nothing a reader or a run depends on is cut by mistake.

**Argument.**

A cull can break a reader or a run that depends on the removed text. A diff shows the lines removed, not who depends on them. A Plan agent lists what goes and what it touches. A refuter tries to break that plan, and looks for a simpler route. A second read catches what the first one misses.

The owner ruled in chat on 2026-12-03 at 13:16 CST. Every cull runs through a plan and a refute first. The owner also asked to be told whether tests are needed, and which.

**Evidence.**

- Owner ruling, 2026-12-03 13:16 CST, in chat, on cullings: "running through a plan+refute".
- D91, review-only plugins, is the nearest removal record. It answers how one removal is done, not how culls are planned. So this record is new.

**Checks.** none. No check reads a plan, so the report is the only proof.

Kind: process
Home: CLAUDE.md
