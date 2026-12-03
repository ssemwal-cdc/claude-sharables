---
id: D80
slug: dashboard-publishing-pattern
kind: decision
status: settled
date: 2026-09-15
---
# Publish through the widget

**Rule.** Each skill ships one publish script, `publish_dashboard.py`, with its dashboard page built into it. Copy that one file into the workspace, and render the output through the widget.

**Outcome protected.** A reviewer gets a one-click dashboard from either plugin, built the same way.

**Argument.**

Each skill keeps a shell, its `dashboard.css` and `dashboard.js`, and the publish script under its assets folder. Edit the three source files, then run `python3 scripts/shared_blocks.py --sync`. Never edit the built section of the publish script.

`scripts/build_page.py`, the page build script, writes the built section of the publish script, marked `#__BUILT:page__`. The built section holds two pages. `PAGE_DEFAULT` has the stylesheet and script inline, and a normal run publishes it. `PAGE_CDN` keeps the pinned tags as CDN tags, and the `--cdn` flag publishes it.

Owner ruling fb-1231-2, 2026-11-30 12:31 CST. The owner replied "approved" to "One-file publish script, with the template inside it, so nothing can drift."

Step 0 copies only that one file into a workspace state folder. One file is never a mix of old and new parts. Older copies of `dashboard_template.html`, `dashboard.css` and `dashboard.js` stay where they are. Nothing reads or deletes them (D52, never delete the workspace folder).

The output renders through the widget host and never to chat. See D16, render dashboards with show_widget.

Match this shape when porting. If a new skill deviates, say so rather than normalising it quietly.

**Evidence.**
- Both plugins have rendered through the widget since 2026-08-12.
- The shell split into `dashboard.css` and `dashboard.js` was built 2026-11-11.

**Checks.** `scripts/validate.py` fails a `SKILL.md` that names a missing `${CLAUDE_PLUGIN_ROOT}` path, and fails a bare relative asset path. `shared_blocks.py --check`, which `validate.py` runs, fails a publish script whose `#__BUILT:page__` section is stale or cannot be built. An asset that no `SKILL.md` names is a note, not a failure.

Kind: process
Home: scripts/validate.py
