---
id: D117
slug: pinned-repo-cdn-assets
kind: decision
status: settled
date: 2026-10-21
---
# Dashboards may load fixed assets from a pinned repo copy

**Rule.** A dashboard may load its fixed CSS and JS from this repo through jsdelivr `/gh/`. The URL names a full commit sha. The tag carries an SRI `sha384` hash. Both are required.

The stylesheet loads from a written `<link>` tag. The script loads by code. The shell holds a loader that creates the `<script>` element. The loader sets its `src`, `integrity` and `crossOrigin`. F217, a written script tag never runs in the widget, is the reason.

The load is off by default. `publish_dashboard.py` builds the code into the page, and only the `--cdn` flag keeps the pinned loads. A normal run never passes `--cdn`.

The switch stays off until a real pinned dashboard renders in the real chat widget. That live check is the owner's. The session plans to ask for it after the merge; that plan is not part of the ruling.

The repo stays public on the `ssemwal-cdc` account under its current name. Merges keep the pinned commit: merge method `merge`, never squash or rebase.

**Outcome protected.** A dashboard stays small enough to render in one read. The code it runs is the code reviewed in this repo.

**Argument.**

D95, a skill never shapes its way past a filter, bars a run from hiding what it does. A pinned load is not that. This repo holds the reviewed code. The pin names one commit. The 2026-11-11 probe showed that a wrong hash blocks the load. Without the pin and the hash it would be unreviewed code. So both are the whole condition.

The pin only resolves while the repo is public and keeps its name and account. See D13, keep this repo public. A squash or rebase merge rewrites the commit, and the pinned sha would stop resolving.

Owner ruling, 2026-10-21. The probe in F216, the widget runs scripts late, showed a pinned script loads when code adds it.

Owner ruling, 2026-12-03 12:38 CST (feedback fb-1238-1): the option was "Keep and repair it" and the owner replied "approve".

**Status.** Built and pinned. Off by default. Not yet seen in the real widget.

- The check is `check_asset_pins` in `scripts/shared_blocks.py`. `validate.py` runs it in the call list that `--check` shares. Its tests are in `scripts/test_asset_pins.py`.
- `python3 scripts/shared_blocks.py --pin <sha>` writes the sha and the `sha384` into every pinned or placeholder load in every shell. It also writes `crossorigin="anonymous"` into each tag. The placeholders are `__PIN_SHA__`, `__PIN_CSS_SRI__` and `__PIN_JS_SRI__`.
- Each dashboard shell is a template plus `dashboard.css` and `dashboard.js`. Publish inlines every asset by default. With `--cdn`, a pinned link or loader stays a CDN load. One that still holds `__PIN_` is inlined. Inline fallback lasts one run: D118, a flag that is never stored.
- The loader is an inline `<script id="dash-loader">` in the shell. It sets `data-dash` on the script it creates. Its `load` and `error` events call `__dashSettle`, so the guard counts it as it counts the link.
- The default page holds no `createElement("script")` text, because publish replaces the loader with the inlined code.

**What the check refuses.** Each refusal is a check failure.

- In a shell, a `<script src>` or `<link href>` must be the pinned form or the placeholder form. Its file must sit in that shell's own `assets/` folder.
- In a shell, code that creates a script must use the literal `createElement("script")`. It must set `src` to a pinned URL string.
- Any other `createElement` form that could name a script is refused. So is `setAttribute` on `src`, `integrity` or `crossorigin`. JS comments are ignored.
- That loader's `integrity` must be the `sha384` of the file at the pin. Its `crossOrigin` must be `"anonymous"`. The loader has no tag, so this is the only integrity check the path has.
- In a shell, a CDN URL in an inline script or style must be the pinned form.
- In a shell, no CSS `@import`. See D119, the ruling on CSS imports.
- In an assets `.js` or `.css` file, no URL on `cdn.jsdelivr.net`, `unpkg.com`, `cdnjs.cloudflare.com` or `esm.sh`.
- In an assets `.css` file, no `@import`.
- A URL inside an HTML comment passes. Publish strips comments first.

**Pin form.** A pin is a full 40-hex sha. The check reads three states: pass, fail and unknown. The sha must exist, be an ancestor of HEAD, and hold the same file as HEAD. The `integrity` must be the `sha384` of that file at the pin. A short sha or a ref fails. A clone with no git, or a shallow clone that lacks the pinned sha, gives unknown, never a pass. One pin per plugin: D120, the rule that `--pin` carries out.

**Merges.** The merge tool appends a claim commit on top of the PR head. It does not rewrite branch commits, so the pinned commit survives. Read in the merge tool's source, 2026-11-11.

**Evidence.**

- Probe, 2026-10-21: a `<script src>` from `cdn.jsdelivr.net/gh/ssemwal-cdc/claude-sharables@<full sha>` loaded in the widget, added by code.
- Owner probe, 2026-11-11: a script and a stylesheet with the correct sha384 loaded. The same files with a wrong value were blocked. See F216, the widget runs scripts late.
- Owner probe, 2026-11-30: a written script tag gave no load signal. The same script added by code loaded. See F217, a written script tag never runs.

**Known limits (notes, not debts).** Found in review round 3 of the pin check, 2026-11-11. None is a debt.

- The check does not read `.htm`, `.mjs`, nested asset folders, iframes or SVG `href`. These are attacker-only forms.
- `@import url("data:...")` passes in a shell's inline `<style>`. It is refused in an assets `.css` file.
- An `@import` inside a CSS comment in an assets `.css` file raises a false alarm.
- The CDN host check is a four-host denylist: the four hosts named in the refusals above.
- The loader check reads `src`, `integrity` and `crossOrigin` set as properties. A `setAttribute` form is refused.
- A body that creates several scripts shares its `integrity` strings across them. Each shell creates one.
- The comment blanker does not parse regex literals. A regex can hide a real comment or invent one. The shipped loader has no regex.
- The check does not read `createElementNS`, `document.write` or `import()` bodies as loaders.

**Checks.** `scripts/test_asset_pins.py`, with `check_asset_pins`. `scripts/test_skill_code.py` runs the created script, its banner paths and the default page.

Kind: process
Home: scripts/shared_blocks.py
