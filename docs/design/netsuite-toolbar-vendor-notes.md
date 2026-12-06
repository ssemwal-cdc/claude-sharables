# Vendor filter width: design notes

Mockup: `docs/design/netsuite-toolbar-vendor.html`. Screen: the NetSuite approval dashboard
toolbar (skill `netsuite-approval-double-check`, assets `dashboard_template.html` and
`dashboard.css`, layout template v25).

Sizes drawn: 390 wide and 1280 wide (the dashboard column is 980). `layout.py devices` reads
"unknown" for this repo, so both sizes come from the brief. Themes: light and dark.

Today's behaviour is the default (the global port-keeps-behaviour rule: a fix keeps today's behaviour). Every rule but the two in item 1
is copied from `dashboard.css` as it stands.

1. Cap each toolbar group at the toolbar's width.
   What: `.fgrp{min-width:0;max-width:100%}` and `.fgrp select{min-width:0;text-overflow:ellipsis}`.
   Cause: `dashboard.css` `.fgrp` has `flex:0 0 auto` and `white-space:nowrap`, and a select's
   default `min-width:auto` keeps it at its widest option. Chromium sizes a closed select to its
   widest option, not the chosen one, so the defect shows with "All" chosen.
   Measured in headless Chromium at 390 wide (state `#solo=1`): page overflow 188px today, 0px with
   the fix, for a 76-character name. Short names render the same with and without the fix.
   Gain: no sideways page scroll for any name length. Loss: none seen at 390 or 1280.
   Pick: yes.
2. Ellipsis inside the closed select.
   What: Chromium draws "…" at the cut (seen in the PNG). A browser that ignores `text-overflow`
   on a select clips the text instead. The cap in item 1 holds either way.
   Gain: the reader sees the name was cut. Loss: the count " (N)" that `dashboard.js` `opts()`
   adds at the end is hidden when the name is cut.
   Pick: yes.
3. Apply to every `.fgrp`, not to `#fVendor` alone.
   Gain: a long type name gets the same guard, with one rule. Loss: none; Sort and Type render
   the same as today with short text.
   Pick: yes.
4. An extra desktop cap on the vendor select (`max-width:22rem`). Mockup control: Desktop cap,
   with Hide option.
   Gain: a long name takes less of the first row at 1280. Loss: the search box shrinks to about
   150px and Reset drops to its own row, so the toolbar grows a row.
   Departs from: today's desktop toolbar, where the search box takes the row's free width.
   Pick: no.
6. The mockup's selects carry `aria-label`. That is mockup-only: today's selects have none, and
   `.tbl` is a bare span with no label association. Adding an accessible name is a separate fix.
5. Show the full name on hover with a `title` on the vendor select.
   What: `dashboard.js` sets `vSel.title` to the chosen vendor's name. This is a script change,
   outside a CSS fix.
   Gain: the cut name is readable without opening the list. Loss: one more line in the loader.
   Pick: optional; builder's call.
