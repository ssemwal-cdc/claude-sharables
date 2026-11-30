---
id: pending
slug: written-script-tag-never-runs
kind: finding
status: observed
date: 2026-11-30
---
# The widget never runs a script tag written in the page

**Outcome protected.** A reviewer sees the dashboard on the first render, with no red banner.

**Argument.**

The first run of both plugins on 2026-11-30 showed the red CDN banner. Procore was v50 and NetSuite was v48. Each run had to render the whole page a second time.

The pinned files were not at fault. On 2026-11-30 jsdelivr served both with the `sha384` values the tags carry.

The owner ran a probe in the chat widget the same day. A stylesheet tag written in the page loaded. A `<script src>` tag written in the page gave no load signal after 6 seconds. The same script loaded when code added the tag. The probe ran on a `claudemcpcontent.com` host.

So the widget does not run an external script that the page markup holds. The shells carried `dashboard.js` as such a tag. The earlier probes added their tags by code, so they did not see this. See F216, show_widget scripts run after load.

The missing guard was one real render. No pinned dashboard was rendered in the real widget before the pins merged.

**Evidence.**

- Owner field runs, both plugins, 2026-11-30: red CDN banner on the first render.
- Owner probe, 2026-11-30 12:31 CST: lines K to O, as stated above.
- Fix: publish inlines by default. See D117, pinned repo assets.

**Checks.** `scripts/test_skill_code.py` holds the default-inline cases.
