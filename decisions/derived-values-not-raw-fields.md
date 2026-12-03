---
id: D121
slug: derived-values-not-raw-fields
kind: decision
status: settled
date: 2026-11-30
---
# Return derived values, not raw fields

**Rule.** Return derived values, never the raw text of a field that trips the output filter. Name each such field in the skill. A read returns only the values the review needs: amounts, dates, ids, and yes or no on a keyword. A subtype is matched exactly in the page against the config keys, and returned as true or false. A value the page cannot derive is unreadable, and is reported by name. D21, never trust a blocked marker, governs that case. It is not a route past the filter. D95, a skill never shapes its way past a filter, still holds.

**Outcome protected.** A run finishes its review without blocked reads, and no raw record text is forced through.

**Argument.**

The owner ruled on 2026-11-30 at 12:31 CST, in chat. Name the fields that trip the filter, and return only the derived values the review needs.

The owner's reason is clarity for the reader. It is not shaping past a filter.

The filter blanks one field at a time. F168, the output filter blanks one field, not the call, is the finding behind that.

Derived values keep the raw text out of the read. The review still gets every amount, date, id and yes or no it needs.

**Evidence.**

- Owner ruling, 2026-11-30 12:31 CST, in chat.
- Seen 2026-11-30 in a Procore run. F‹procore-run-nov30-field-notes›, the field-run finding, records it: the ICR `description` text tripped the output filter when read back raw. The text holds URL query strings. A subtype string that looks like Base64 tripped the filter too.
- F168, the output filter blanks one field, not the call.

**Checks.** none

Kind: process
Home: plugins/procore-open-items-review/skills/procore-open-items-review/SKILL.md
