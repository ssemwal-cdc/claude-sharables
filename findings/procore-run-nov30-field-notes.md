---
id: pending
slug: procore-run-nov30-field-notes
kind: finding
status: observed
date: 2026-11-30
---
# The 2026-11-30 Procore field run gave four results

**Outcome protected.** A Procore run compares each invoice on the true field pair, and names the cause of every skip.

**Argument.**

The owner pasted one Procore session's notes into chat on 2026-11-30 at 12:03 CST.
The notes show four results. Each is observed once. None is measured across runs.

First, the previous-certificates check gave false mismatches. It compared `total_completed_and_stored_to_date`. That field gave a false mismatch on every invoice of Vendor A. The true pair is `total_earned_less_retainage` on the previous requisition, against `less_previous_certificates_for_payment` on the current invoice. Skill version 52 names that pair.

Second, the output filter blocked ICR description text. That text holds URL query strings. A subtype string that looks like Base64 was blocked too. The response is D121, derived values not raw fields.

Third, attachment links expired after about 60 seconds. Per-tab batches worked. Each tab ran navigate, fetch, wait and read in one batch. D24, batch attachment reads inside one presigned window, is the rule that fits this.

Fourth, 18 of 34 items were skipped. The notes say most had one reason. They do not name that reason. The cause stays unmeasured.

**Evidence.**

- Owner notes, pasted into chat 2026-11-30 12:03 CST. One Procore session.
- Result 1, per the notes. Every invoice of Vendor A gave the false mismatch.
- Result 2, per the notes. The ICR `description` text was blocked when read back raw.
- Result 3, per the notes. "About 60 seconds" is the notes' figure. The exact window is unmeasured.
- Result 4, per the notes. 18 of 34 items skipped. The reason is unmeasured.

**Checks.** none
