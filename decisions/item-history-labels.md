---
id: pending
slug: item-history-labels
kind: decision
status: settled
date: 2026-12-03
---
# Label each row against the last review

**Rule.** Each dashboard row says how it stands against the last published review: New, Changed, `since`, or Unchanged. The Procore dashboard groups skipped rows by cause. The baseline moves only when a publish succeeds.

**Outcome protected.** A reviewer sees what needs a fresh look without reading every row again.

**Argument.**

A row waiting on the reviewer for days looks the same as one that appeared today. Labels against the last review separate them.

The labels compare the log with the last review the reviewer was shown. A run that stops before publish shows nothing, so it must not move that baseline. Otherwise the next run counts a row the reviewer never saw as already seen, and drops its New label.

`publish_dashboard.py` writes `lastPublishedRunTime` once the page is on disk. The skill keeps the previous baseline when that stamp trails `lastRunTime`. A failed stamp write only adds labels, so it fails toward showing more.

The log keeps the verdict before any demotion, and publish demotes it. Publish therefore runs the last review's verdict through the same demotion before it compares. Without that, a demoted row reads "Changed, was Clear" on every run.

Precedence is New, then Changed, then `since`. `hist_for` returns no `since` on a New row or a verdict change, because a new verdict starts its clock over. A Changed row can have a different cause: an amount, a field or an attachment. It keeps its verdict, so it shows `since` beside Changed.

**Evidence.**

- Owner ruling fb-1231-2, 2026-11-30 12:31 CST. It approved item history labels and grouped Procore skips. The brief for this work cites it. The owner's words are not quoted here.
- The session's picks under that ruling:
  - `since` shows on a waiting verdict that held through the last review, counted in calendar days.
  - Grouped Procore skips keep each item's Read and Carried lists.
- Departs from: the pick that `since` shows on every waiting verdict. New rows and verdict-change rows show no `since`. The owner has not ruled on the departure.

**Checks.** `scripts/test_skill_code.py`, section 30, publishes both dashboards from fixture logs and reads each row's label. Cases in that file cover the publish stamp, the kept baseline and the demoted last verdict.

Kind: process
Home: plugins/_shared/skill-history-fields.block
