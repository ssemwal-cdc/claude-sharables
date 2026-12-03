---
id: pending
slug: skill-rule-said-once
kind: decision
status: settled
date: 2026-11-30
---
# A skill states each rule once

**Rule.** A skill states each rule once, at the step a run needs it. Another section points to that step by its heading. The rule covers one skill's wording. A synced shared block counts as one statement (item 4).

1. **One wording.** Each rule has one statement in the skill. No summary, checklist or later section repeats it.
2. **Pointer.** A section that needs the rule names the heading where it is stated. It does not copy the rule.
3. **Contradiction.** If two statements of a rule disagree, the run takes the stricter, read-only reading.
4. **Shared blocks.** A rule both skills share is one canonical block in `plugins/_shared/`. Edit it there, then sync. A synced copy in each skill is one statement, not a repeat. D58, sync shared blocks from canonical.
5. **Safety prose.** A rule a run must read stays in the spine. It never moves to a reference file that loads on demand. D62, thin spine plus reference modules.

**Outcome protected.** A run reads one wording of each rule, so runs act the same.

**Argument.** Rules were repeated across sections. Some repeats contradicted each other. Each repeat is read on every run. A run cannot act the same on two wordings. So each rule keeps one statement, at the step that needs it.

**Evidence.**

- Owner ruling, 2026-11-30 12:31 CST, in chat: "agreed", approving "Trim repeated skill text".
- Field run: rules repeated across sections, some contradicted each other, and each repeat is read on every run.
- The number of repeats in each skill is `unmeasured`.
- Written 2026-12-03 14:26 CST.

**Checks.** None. No check counts repeated rules. `scripts/check_records.py` checks this record's form and its citations only.

**Related.** D85, skill prose pass, split each prompt into a spine and references. D94, in-skill onboarding, already keeps the scheduled prompt from restating skill rules.

Kind: process
Home: plugins/_shared/, plugins/netsuite-approval-review/skills/netsuite-approval-double-check/SKILL.md, plugins/procore-open-items-review/skills/procore-open-items-review/SKILL.md
