---
id: D106
slug: skipped-rows-compact
kind: decision
status: settled
date: 2026-10-07
---
# A skipped row publishes compact

**Rule.** A skipped item carries only the keys in `SKIPPED_KEYS`. They are its link fields, head, attachment names, amount, `hist` and `cause`. The publish script strips every comment from the page except the two data markers. It writes no second copy.

Every Procore row, skipped or not, then loses the fields the page cannot use. `trim_unread` in `publish_dashboard.py` runs after the skipped rows are compacted:

- `step`, `subtype` and `key` go from every row. The page never reads them. The script reads `key` before the cut, for its warnings.
- `wf` stays on `com` and `cco` rows only. A `com` row's link picks its collection from it. Every other row drops it.
- `wfId` goes when it equals `id`.
- `att` and `carried` go when empty. The page tests both for truth.
- `campus` and `bldg` go only when the page would derive the same pair from `projLabel`. Otherwise both stay. The page takes `campus` from the first piece of a split on ` · `. It takes `bldg` from the text between the first and second ` · ` (`dashboard.js` ~:10). A skipped row never carried them, so its derivation is unchanged.

Departs from: the planned cut list (campus and bldg on every row). A row whose project name holds ` · ` or starts with ` - ` keeps them, so the campus filter stays right. The cut list is the session's plan, not the owner's words. The owner's words were "safe cuts now, columnar later" (2026-12-03 13:16 CST).

Detail on a flagged or clear row is capped at 240 characters. The full text is one read-only `sendPrompt` click away. The cap lives in shared block `pub-detail-cap`.

**Next step.** Columnar rows: one list of field names, then one value list per row, so each field name is written once. The page would read each row through the field list. It changes `dashboard.js`, so it waits.

**Outcome protected.** The render fits one read, so the reviewer sees every row.

**Argument.**

A skipped row is one line and a head. Nobody acts on its facts or detail.

Every row pays for each field it carries. A field the page never reads, or a value that repeats another field, costs bytes in every row. The cut list takes only those, so it changes no render.

The slim copy saved little. See F123, the slim build is no fallback.

**Evidence.**

- Owner ruling, 2026-12-03 13:16 CST: "safe cuts now, columnar later". The cut took the 62-item fixture page from 121,323 to 109,233 bytes, 12,090 less (10%). The skipped-row compaction came from the 67-item field run of 2026-10-07.

**Checks.** `test_field_run`, `test_cut_always_fields`, `test_cut_conditional_fields` and `test_cut_render_same` in `scripts/test_skill_code.py`.

Kind: process
Home: plugins/procore-open-items-review/skills/procore-open-items-review/assets/publish_dashboard.py
