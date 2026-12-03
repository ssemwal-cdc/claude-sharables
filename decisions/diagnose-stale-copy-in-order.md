---
id: D47
slug: diagnose-stale-copy-in-order
kind: decision
status: settled
date: 2026-08-24
---
# Diagnose stale copies in order

**Rule.** Check the install version, then the workspace publish script's `TEMPLATE_VERSION`, then the render date on the widget.

**Outcome protected.** A maintainer fixes the copy that is actually stale.

**Argument.**

The stale-copy family has three members and three different fixes.

A stale install needs the two-command update and a restart. A stale workspace copy needs the Step 0 copy to run. A stale dashboard needs a re-render.

The symptoms overlap almost completely, so the order matters.

Check the installed version against `main`. Then check the workspace publish script's `TEMPLATE_VERSION` against the layout template version that the plugin's `SKILL.md` states. That is a direct check rather than an inference from a modification date. Then check the render date on the widget.

The publish script is one copy, so its `TEMPLATE_VERSION` names the whole build. A uniformly old copy shows an older number than `SKILL.md` states. `SKILL.md` is the fixed point because it ships with the plugin. The version marker in the publish script alone never caught a stale copy. See F199, the version check missed lockstep staleness.

Owner ruling fb-1231-2, 2026-11-30 12:31 CST. The owner replied "approved" to "One-file publish script, with the template inside it, so nothing can drift." This rule follows it.

**Evidence.**

- Recorded 2026-08-24 after two wrong diagnoses in 2026-08.
- `scripts/validate.py` fails unless `SKILL.md`, the template marker and the publish script's `TEMPLATE_VERSION` agree.
- An old chat replays an old dashboard. See F30, old chats replay old dashboards.
- The terminal list sees CLI installs only. See F49, plugin list sees CLI installs.
- A run set the version line wording. See F50, a run set version wording.

**Checks.** `scripts/validate.py`, through `shared_blocks.py --check`, pins the three version sites. `scripts/test_skill_code.py` no longer checks the version.

Kind: process
Home: scripts/validate.py
