# Item labels and skipped groups: design notes

Mockups: `procore-dashboard.html` and `netsuite-dashboard.html` in this folder. They are informed
mockups. Each one copies today's `dashboard.css` and adds one `<style id="new-css">` block, which
is the only CSS the builder adds. Procore adds about 1.0 KB of CSS. NetSuite adds about 0.35 KB.
Each row gets one extra span, and each Procore skipped cause gets one `<details>`.

Widths: 390, 1200 and 1600 from `SHOT_WIDTHS` in `scripts/measure_float.js` (D81, device
usability check), plus 920, the widget host width in the same file. Themes: light and dark. The
shipped page follows `prefers-color-scheme` only. The mockup adds a `data-theme` switch for
review. The builder must not ship that switch.

Deep links: `#s=` state, `t=` theme, `w=` width. Options: `place=meta|title`, `unch=row|legend`,
`since=all|flag`, `sum=1|0`, `ann=1|0` (the dashed notes on the page). Focus ids for each pick:
`hl-first` (item 3, the first row's label), `legend` (item 4), `since-first` (item 5), `chg-count`
(item 6), and `skip-groups` (item 8, Procore only).

## 1. The label rules

Each row compares this run with the item's entry in the prior run's log.

| This run, against the last review | Change slot | Verdict slot |
|---|---|---|
| Not pending in the last review: no log entry, or its `lastSeenPending` is older than the last run | **New** | verdict only |
| Verdict differs | **Changed** + `was <old verdict>` | verdict only (the clock restarts) |
| Same verdict, but a carry-ending change: amount, a checked field, or a new attachment | **Changed** + what changed | `since` if the verdict qualifies |
| Same verdict, nothing changed, and the verdict qualifies for `since` | none | **`<Verdict> since <date> · N days`** |
| Same verdict, nothing changed, otherwise | **Unchanged since last review** | verdict only |

- "Changed" reuses the skills' own carry triggers: Procore `SKILL.md` "On each run", and NetSuite
  `SKILL.md` "A new attachment ends the carry". "Changed" has no second definition.
- `since` is attached to the verdict label, so the row reads "FLAGGED since ‹date› · 23 days".
  The word "Flagged" does not show twice on one row.
- N days is computed at render, from the verdict's start date to today. The day count is the same
  kind of data as the existing `daysSince` (Procore `dashboard.js`) and `ageDays` (NetSuite).
- A verdict that turns to Flagged this run shows Changed, `was Clear`. "Flagged since" starts on
  the second flagged review in a row.

**Precedence.** New, then Changed, then `since`, then Unchanged. New and Changed fill the change
slot, and only one of them shows. `since` can show beside Changed when the verdict held and a
figure moved. `since` hides Unchanged, because the clock already says nothing changed.

## 2. The fields a builder needs

Per item, in each skill's log (`_procore_review_log.json`, `_netsuite_review_log.json`):

- No `firstSeen`. New reads the existing `lastSeenPending`, so an item that left the queue and
  came back shows New again.
- `verdictSince`: the date of the first run of the current, unbroken verdict. It replaces a
  flag-only `first_flagged`, so one field serves every verdict.
- `prevVerdict` and `prevAmount`: what the last review said. These are read from the prior entry
  before it is overwritten.
- `changed`: a list of `verdict`, `amount`, `field:<label>` or `attachment`. It is empty when
  nothing changed.
- Procore skipped items only: `skipCause`, one key from item 8.

Published per row, as one derived key: `hist: {k: "new"|"chg"|"same", was: "<text>",
since: "<YYYY-MM-DD>"|null, atLeast: true|absent}`. Procore `publish_dashboard.py` `SKIPPED_KEYS` strips every key that it
does not list, so `hist` and `cause` must be added to that list. Run level: `firstRun: true` when the
log had no prior run.

## 3. Where the label sits. Pick: after the verdict

- **After the verdict, on the meta line** (`place=meta`). Gain: the verdict and its history read as
  one phrase, and the title row stays as it is today. Loss: the meta line is longer and wraps at
  390. Pick.
- **In the title row, before the amount** (`place=title`). Gain: the label sits in the column that
  the eye scans. Loss: it competes with the amount, and the title wraps sooner. Today's
  comment in `itemRow` (Procore `dashboard.js`) keeps the verdict off the title for this reason.

## 4. The Unchanged label. Pick: on each row

- **On each row, quiet** (`unch=row`): grey text with no fill, as the owner asked. Pick.
- **One legend line** (`unch=legend`): "A row with no label is unchanged since last review." Gain:
  it meets house rule `ux-label-once`, because this phrase is a status word and not data. Loss: it
  departs from the owner's list of four labels.
- The verdict label already repeats on every row today (`vlab` in both `dashboard.js` files).
  That is the precedent for a per-row status word.
- `label_once.py` on the rendered mockups flags "new" and "changed" (3 to 4 times each). It also
  flags today's verdict words ("clear" 8 times). The new hits are per-item state, of the same kind
  as the verdict, so I read them as data. The design reviewer may rule otherwise.

## 5. Which verdicts carry `since`. Pick: every waiting verdict. Owner grant: yes

- **Flagged only** (`since=flag`), as the brief names it.
- **Every verdict that waits on someone** (`since=all`): Flagged, Skipped and Gate unknown in
  Procore, and Flagged and History open in NetSuite. Gain: the Procore skipped items that have
  been stuck for 60 days are the field case. Loss: it reaches past the brief's wording. Pick.
- Clear, Ties out and Vendor tied never carry `since`. These verdicts are not stuck. They wait for
  the person's own response.

## 6. Change count line. Pick: shown

The freshness line ends "· 6 new, 5 changed since last review". When nothing is new or changed,
it ends "· Nothing new or changed since last review" (house rule `ux-all-is-well`). Cost: one
string, and no CSS. The floating bar summary (`window.__vsum`) could add "· N new". That is not
drawn here.

## 7. States with no history

- **First run** (no state file): no labels. The freshness line says "First review: history labels
  start with the next run." See `#s=first-run`.
- **An item logged before this ships** (no `verdictSince`): its prior entry already holds
  `verdict`, `amount` and `lastSeenPending`, so New, Changed and Unchanged work as in the table. It
  is never New just because a field is missing (D41, three states, never a boolean). Only `since`
  lacks a start date. It uses the prior `reviewedOn` and reads "since at least ‹date› · 17+ days",
  with `atLeast: true`. Drawn on Procore doc 16 (Gate unknown, `since=all`) and NetSuite doc 4
  (History open).

## 8. Procore skipped items, grouped by cause

- One `<details>` per cause, in one card with the skipped warn rail. The count is at the right.
  "N new" shows when the group holds new items. Groups sort by count, largest first, and Other is
  always last. See `#s=default` and `#s=skip-open`.
- The section heading "Not ready for review (18)" stays. It is no longer a toggle: the cause rows
  are short enough to show at all times. `showSkipped` and `toggleSkipped` (Procore `dashboard.js`)
  go away.
- Open an item line: the doc, the amount, the history label, the project, the vendor, and Open in
  Procore. When every item in a group has the same `head`, that head shows once at the top of the
  group. Otherwise, each item shows its own head.
- Counts follow the filter, with the existing `ofTotal` "9 of 13" form. A group with no item in the
  filter is hidden. See `#s=filtered`.
- `render()` rebuilds `#skipwrap` on each filter change, so the open groups must be kept in a
  variable (a set of cause keys) and restored. This is the same job that `showSkipped` does today.
- Inside a group, items follow the page sort (D40, newest first by default). No new view key is
  needed (D39), because no default changes.
- Cause keys, from the Procore `SKILL.md` skipped outcomes:

| `skipCause` | Row label |
|---|---|
| `cost-blank` | Accepted cost is blank in Procore |
| `no-support` | No support attached |
| `support-unread` | Support could not be read (scanned, expired, unsupported, timed out, read failed, partly read, download needed) |
| `no-folder` | Support not read: no folder connected |
| `not-mapped` | Cost field not mapped in setup |
| `proposed-mismatch` | Vendor Proposed does not match the proposal |
| `not-added-up` | Commitment could not be added up |
| `check-not-run` | A check could not run |
| `other`, or a missing key | Other. Each item shows its own head and is never dropped |

**Departs from:** Procore `dashboard.js` `itemRow`, the skipped branch. Today a skipped row has
Show detail, with `Read:` (`att`) and `Carried forward, not re-read` (`carried`). The grouped item
line drops both, to keep the page small. D106 (skipped rows publish compact) notes that nobody acts
on a skipped row's detail. If the owner wants them back, a `title` on the item line is the
cheapest home. This question does not block the build.

## 9. Review-only

Labels and groups add no response or decision control, and no "mark as seen" control (D91,
review-only; D38, never rename a marks key). `<details>` opens and closes, and it changes nothing
in Procore.

## Could not decide

- Whether the day count should change colour past a line, such as 14 days. NetSuite already turns
  "days pending" red past 14 days. Today the count takes the verdict colour.
- Whether the owner's "Flagged since" should also count runs ("3 reviews") instead of days. Days
  are drawn.
- The cause vocabulary in item 8 is the builder's to put into the Procore `SKILL.md` and
  `publish_dashboard.py`. A designer cannot write there.
