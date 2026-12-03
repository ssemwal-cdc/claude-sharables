---
id: D118
slug: inline-fallback-per-run
kind: decision
status: settled
date: 2026-11-11
---
# A publish flag lasts one run

**Rule.** Publish inlines every dashboard asset by default. A run may pass `--cdn` to load the pinned copy. The flag is for that run only. Nothing stores it. The next run inlines again. `--inline` is still accepted and equals the default.

**Outcome protected.** A dashboard renders on the first try. A run that tried the CDN leaves nothing behind for the next run.

**Argument.**

A stored flag has no way back. Once set, every later run would use the CDN, and a failed load would repeat on each run.

After a CDN banner the run copies the plugin's asset files again, then publishes with no flag. On a normal run that banner means that the workspace copies are old. See D77, render first, believe the guard: the CDN banner is an observed failure.

**Evidence.**

- The publish script reads `--cdn` for one run and never stores it.
- The same script inlines by default, and under `--cdn` it inlines a tag that still holds `__PIN_`.

**Checks.** none.

Kind: process
Home: plugins/procore-open-items-review/skills/procore-open-items-review/assets/publish_dashboard.py
