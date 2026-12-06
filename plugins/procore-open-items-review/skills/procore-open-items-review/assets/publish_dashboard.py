#!/usr/bin/env python3
"""Publish the Procore open items dashboard.

Reads the review log beside this script, injects it into the page built into this file, and writes
index.html, whose contents are then rendered inline with show_widget.

This file is the whole run. It reads the review log and nothing else of the plugin: the page, its
stylesheet and its script, comments stripped, sit in the generated section below as PAGE_DEFAULT
and PAGE_CDN. scripts/build_page.py writes that section from dashboard_template.html,
dashboard.css and dashboard.js. This script only ever replaces the data block between the
sentinels. Nothing here generates HTML, so the dashboard cannot drift between runs.

A normal run publishes PAGE_DEFAULT, which carries the stylesheet and script inline, because the
chat widget never runs a <script src> written in the page. --inline says the same and changes
nothing. --cdn is the opt-in: it publishes PAGE_CDN, where a pinned tag stays a CDN tag. It is off
by default and not for a normal run. The flag is never stored.

Usage:  python3 publish_dashboard.py [--cdn] [--inline] [<output path>]
"""
import json, os, re, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "_procore_review_log.json")
#__SHARED:pub-log-migration__
_LEGACY = os.path.join(HERE, "_review_log.json")
# Both skills used to name this file _review_log.json, differing only by parent folder,
# with both folders under the same Downloads parent. An agent resolving it by bare name
# could read or write the other system's state - which happened. Distinct names make that
# impossible rather than unlikely. Migrate in place on first sight of the old name.
if not os.path.exists(LOG) and os.path.exists(_LEGACY):
    try:
        os.rename(_LEGACY, LOG)
    except OSError:
        LOG = _LEGACY  # cloud-synced folders can refuse the move; keep working
# --cdn is a flag for this one run and is never stored. --inline is accepted and is the default.
CDN = "--cdn" in sys.argv[1:]
_ARGS = [a for a in sys.argv[1:] if a not in ("--cdn", "--inline")]
OUT = _ARGS[0] if _ARGS else os.path.join(HERE, "index.html")

S, E = "/*__REVIEW_DATA__*/", "/*__END__*/"

# The page is built into this file, as PAGE_DEFAULT and PAGE_CDN in the generated section below,
# by scripts/build_page.py. This script is the whole run and reads no other asset file, so a stale
# dashboard_template.html, dashboard.css or dashboard.js left beside it changes nothing, and the
# page can never be of another version than the code that injects the data. Step 0 syncs this one
# file. The review itself is unaffected: its procedure ships in SKILL.md with the plugin.
#__END_SHARED:pub-log-migration__
TEMPLATE_VERSION = "v26"


#__SHARED:pub-payload-serialise__
def serialise(payload):
    """The data block, one compact line per item rather than a pretty-printed tree.

    Nothing reads this JSON by eye - the template parses it - so indentation buys nothing
    and costs both bytes and *lines*, and lines are what turned out to matter. Rendering
    the dashboard means reproducing the whole file through a tool call, so the file has to
    survive being read first, and a file that runs past a single read cannot be handed over
    byte for byte at all. Measured 2026-09-01 on a 62-item Procore queue: 174 KB over 2,834
    lines pretty-printed, past the 2,000-line default read, and the run refused to render
    it. The same payload compact-per-item is 886 lines and 6% smaller.

    Per item, not one blob: compacting the whole payload into a single line is 63 bytes
    smaller again and puts 110 KB on one line, trading the line count for a line long
    enough to be truncated on its own. One item per line is bounded on both axes - here
    the longest came to 1,774 characters.

    So this is load-bearing and not a style choice. Do not tidy it back to indent=.
    """
    parts = ['"%s":%s' % (k, json.dumps(v, ensure_ascii=False, separators=(",", ":")))
             for k, v in payload.items() if k != "items"]
    parts.append('"items":[\n%s\n]' % ",\n".join(
        json.dumps(i, ensure_ascii=False, separators=(",", ":"))
        for i in (payload.get("items") or [])))
    return "{" + ",".join(parts) + "}"
#__END_SHARED:pub-payload-serialise__

# `hist` and `cause` are the history key and the skipped group's reason. A skipped row carries
# both when the log has them, and a row without either is still kept.
SKIPPED_KEYS = ("id", "pid", "cid", "kind", "toolId", "wf", "type", "doc",
                "vendor", "projLabel", "amt", "due", "verdict", "head", "att", "carried",
                "hist", "cause")


def trim_unread(row):
    """Drop the fields the page cannot use from a built row. It never reads step, subtype or key.
    wf picks a com row's collection and a cco row's workflow, so it stays on those two kinds. wfId
    goes when it only repeats id, and an empty att or carried goes (the page tests them for
    truth). campus and bldg are derived from projLabel, so they go too, unless that derivation
    would differ from them: a name with its own " · " splits in the wrong place. A skipped row
    never carried campus or bldg, so its derivation is unchanged."""
    for k in ("step", "subtype", "key"):
        row.pop(k, None)
    if row["kind"] not in ("com", "cco"):
        row.pop("wf", None)
    if row.get("wfId") == row.get("id"):
        row.pop("wfId", None)
    for k in ("att", "carried"):
        if not row.get(k):
            row.pop(k, None)
    if "campus" in row:
        parts = row["projLabel"].split(" · ")
        if (parts[0], (parts[1:] or [""])[0] or "Campus-wide") == (
                row["campus"], row["bldg"] or "Campus-wide"):
            del row["campus"], row["bldg"]
    return row


# The words and the verdicts the shared history rule (below) reads. A verdict waits when a person
# is holding it up: tied and vendor-tied wait on the reader's own response, and clear is done.
HIST_LABELS = {"clear": "Clear", "flagged": "Flagged", "skipped": "Skipped",
               "ungated": "Gate unknown", "tied": "Ties out", "vendor-tied": "Vendor tied"}
HIST_WAITING = ("flagged", "skipped", "ungated")
#__SHARED:pub-history__
def hist_day(value):
    """The leading YYYY-MM-DD of a log date or time, or "" when it is not a real date."""
    head = str(value or "")[:10]
    try:
        datetime.date.fromisoformat(head)
    except ValueError:
        return ""
    return head


def hist_money(n):
    """A figure the way a reader writes it: $1,000 for a whole amount, $1,000.50 otherwise."""
    try:
        n = abs(float(n))
    except (TypeError, ValueError):
        return ""
    return "${:,.0f}".format(n) if n == int(n) else "${:,.2f}".format(n)


def hist_for(it, verdict, prior_day, labels, waiting, prev=None):
    """How one row stands against the last review, or None when the log cannot say.

    `it` is the log entry, `verdict` the one published (a demotion counts), `prior_day` the date
    of the prior run, `labels` the verdict words and `waiting` the verdicts that wait on someone.
    `prev` is the verdict the last review published. The log keeps the verdict before any demotion,
    so the caller passes `prev` through the same demotion; None reads the log's `prevVerdict` as is.
    The precedence is New, then Changed, then `since`, then Unchanged. Only a waiting verdict
    that held through the prior review carries `since`: tied, clear and vendor-tied do not wait,
    and a verdict that just changed starts its clock over. The log's `changed` list is the skill's
    own carry trigger (an amount, a checked field, an attachment), so there is no second
    definition here. No clock is read: the day count is drawn by the page.
    """
    seen_raw = it.get("lastSeenPending")
    seen = hist_day(seen_raw)
    if seen_raw and not seen:
        return None
    # Not pending at the last review: never logged, or last seen before the prior run.
    if not seen or seen < prior_day:
        return {"k": "new"}
    prev = str(it.get("prevVerdict") or "") if prev is None else prev
    changed = [str(c) for c in (it.get("changed") or [])]
    # Two raw verdicts that publish as one word are no change to the reader.
    if prev and prev == verdict and "verdict" in changed:
        changed.remove("verdict")
    if (prev and prev != verdict) or "verdict" in changed:
        return {"k": "chg", "was": ("was " + labels.get(prev, prev)) if prev else "verdict changed"}
    if changed:
        parts = []
        for c in changed:
            if c == "amount":
                was = hist_money(it.get("prevAmount"))
                parts.append("amount was " + was if was else "amount changed")
            elif c == "attachment":
                parts.append("new attachment")
            elif c.startswith("field:"):
                parts.append(c[6:].strip() + " changed")
            else:
                parts.append(c)
        out = {"k": "chg", "was": ", ".join(parts)}
    else:
        out = {"k": "same"}
    if verdict in waiting:
        start = hist_day(it.get("verdictSince"))
        floor = bool(it.get("verdictSinceAtLeast"))
        if not start:
            # No recorded start: the entry's own review date is a floor, and only when it is no
            # later than the prior review, since a verdict set this run proves nothing about before.
            start, floor = hist_day(it.get("reviewedOn")), True
            if start > prior_day:
                start = ""
        if start:
            out["since"] = start
            if floor:
                out["atLeast"] = True
    return out


def hist_stamp(log, path):
    """Mark the run in the log as published, once its page is on disk.

    `lastPublishedRunTime` takes the value of `lastRunTime`. The next run reads it to learn whether
    the baseline fields it finds were ever shown: a run that stopped before this point leaves the
    stamp behind `lastRunTime`, so its baseline stands. A failed write only costs extra labels.
    """
    stamp = log.get("lastRunTime")
    if not stamp or log.get("lastPublishedRunTime") == stamp:
        return
    log["lastPublishedRunTime"] = stamp
    try:
        text = json.dumps(log, ensure_ascii=False, indent=2)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    except (OSError, TypeError, ValueError) as exc:
        print("note: publish not recorded in the log (%s); the next review shows more labels" % exc,
              file=sys.stderr)
#__END_SHARED:pub-history__
#__SHARED:pub-detail-cap__
DETAIL_CAP = 240


def cap_details(items):
    """Cut the `detail` of each flagged or clear row to DETAIL_CAP characters, at a word edge, and mark the cut.

    DETAIL_CAP is about two lines at the width Show detail opens to. The full text stays in
    the review log; a row that was cut carries `dcut`, which draws the Full detail button.
    That button asks the chat to read the text back from the log. It never acts on the record.
    """
    for i in items:
        if i.get("verdict") not in ("flagged", "clear"):
            continue
        d = i.get("detail") or ""
        if len(d) > DETAIL_CAP:
            i["detail"] = d[:DETAIL_CAP].rsplit(" ", 1)[0].rstrip(" ,;:.") + "\u2026"
            i["dcut"] = 1
#__END_SHARED:pub-detail-cap__


VERDICTS = ("clear", "flagged", "skipped", "ungated", "tied", "vendor-tied")
# The type the workflows/instances endpoint wants, which is NOT always the queue's item_type.
# A CCO's workflow hangs off the underlying commitment change order, not the package, and that
# object has its own id - carried per item as wfId. See Step 2 of SKILL.md.
# "com" has no single answer here: one kind covers PurchaseOrderContract and WorkOrderContract,
# and only the item's own wfType says which. This entry is the link's floor, not a gate default -
# a com with no wfType is demoted below rather than allowed to ride on it.
WF = {"icr": "GenericToolItem", "inv": "Billings::Requisition", "cco": "CommitmentChangeOrder",
      "com": "PurchaseOrderContract"}


def split_project(name):
    """Procore names projects '<Campus> - <Building>'. Campus is the outer axis:
    every campus has its own Building 1, so a bare building name collides across
    campuses. A campus-level item becomes 'Campus-wide'."""
    if not name:
        return ("", "")
    parts = re.split(r"\s+-\s+", name, maxsplit=1)
    if len(parts) == 2:
        campus, bldg = parts[0].strip(), parts[1].strip()
    else:
        campus, bldg = parts[0].strip(), "Campus-wide"
    if bldg.lower() in ("campus", "campus-wide", ""):
        bldg = "Campus-wide"
    return (campus, bldg)


#__BUILT:page__
# Generated by scripts/build_page.py from dashboard_template.html, dashboard.css and dashboard.js.
# Edit those three files, then run `python3 scripts/shared_blocks.py --sync`. Never edit this section.
PAGE_DEFAULT = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Procore open items queue</title>
<script>
(function(){
var TRUNC="This dashboard did not render completely — part of the page was lost on the way to "+
  "the screen, so items may be missing. Do not act on anything below. Ask Claude to show the "+
  "dashboard again.";
var CDN="The dashboard's code could not load from the internet (cdn.jsdelivr.net), so nothing "+
  "below is drawn. Do not act on this page. Ask Claude to show the dashboard again.";
var CODE="The dashboard code failed to finish loading, so nothing below is drawn. Do not act on "+
  "this page. Ask Claude to show the dashboard once more. If this banner shows again, tell "+
  "Claude that the dashboard code did not finish loading.";
var shown=[],settled=0,failed=0,armed=0,decided=0,timer=0,okv,kind="";
function want(){
  var n=document.querySelectorAll("[data-dash]").length;
  return n+(document.getElementById("dash-loader")&&!document.querySelector("script[data-dash]")?1:0);
}
function hide(on){var w=document.querySelector(".wrap");if(w)w.style.display=on?"none":""}
function say(m,gone){
  var w=document.createElement("div");
  w.style.cssText="position:sticky;top:0;z-index:999;background:#a32d2d;color:#fff;padding:12px 16px;"+
    "font:500 14px/1.45 -apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif";
  w.textContent=m;
  document.body.insertBefore(w,document.body.firstChild);
  shown.push(w);
  kind=m;
  if(gone)hide(1);
}
function allIn(){var n=want();return n>0&&settled>=n&&!failed}
function sync(){
  var whole=!!document.getElementById("__complete"),ok=whole&&!!window.__dashOK;
  if(decided){
    if(ok&&shown.length){while(shown.length)document.body.removeChild(shown.pop());hide(0)}
    else if(!ok&&whole&&kind===CDN&&allIn()){shown[0].textContent=kind=CODE}
    return;
  }
  decided=1;
  clearTimeout(timer);
  if(!whole)say(TRUNC,0);
  else if(!ok)say(want()&&!allIn()?CDN:CODE,1);
}
function start(){
  var n=want();
  armed=1;
  if(!document.getElementById("__complete")||failed||allIn())setTimeout(sync,0);
  else timer=setTimeout(sync,n?8000:1500);
}
window.__dashSettle=function(bad){
  settled++;
  if(bad)failed=1;
  if(armed&&(bad||settled>=want()))setTimeout(sync,0);
};
try{Object.defineProperty(window,"__dashOK",{configurable:true,
  get:function(){return okv},set:function(v){okv=v;if(decided)sync()}})}catch(e){}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start);else start();
})();
</script>
<style>
:root{--dash-css:1;color-scheme:light dark;--ink:#141413;--surf:#f6f5f2;--sunk:#f1f0ec;--ctl:#c9c8c2;--ctl2:#9a9992;--ctl-on:#eceae4;--inv:#ffffff;--ink-hi:#000000;--ink2:#5f5e5a;--ink3:#8a8983;--line:#e5e4df;--bg:#faf9f7;--card:#ffffff;--ok-bg:#eaf3ea;--ok-fg:#1f6b33;--ok-line:#bcd9c1;--bad-bg:#fceceb;--bad-fg:#a32d2d;--bad-line:#eec4c2;--warn-bg:#fbf1dd;--warn-fg:#8a5a0b;--warn-line:#ecd7ae;--acc-bg:#e9f0fa;--acc-fg:#1a5da8;--acc-line:#bcd2ee;--r:9px;--r2:14px;--sh1:0 1px 2px rgba(20,20,19,.04),0 4px 14px rgba(20,20,19,.05);--sh2:0 2px 6px rgba(20,20,19,.05),0 10px 28px rgba(20,20,19,.09);--sh3:0 -1px 6px rgba(20,20,19,.03),0 12px 34px rgba(20,20,19,.16);--ring:rgba(20,20,19,.05)}
*{box-sizing:border-box}
body{margin:0;padding:22px 20px;background:var(--bg);color:var(--ink);font:400 15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:980px;margin:0 auto}
h1{font-size:24px;font-weight:650;letter-spacing:-.015em;line-height:1.2;margin:0}
h2{font-size:15px;font-weight:600;margin:26px 0 0}
.sub{font-size:13px;color:var(--ink2);margin:4px 0 0}
.pill{font-size:12px;font-weight:550;padding:4px 11px;border-radius:999px;white-space:nowrap;box-shadow:inset 0 0 0 1px var(--ring)}
.top{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;flex-wrap:wrap}
.top>div:first-child{flex:1 1 300px;min-width:0}
.fresh{font-size:12.5px;color:var(--ink2);margin:8px 0 0}
.fresh.stale{color:var(--warn-fg);font-weight:500}
button.primary{background:var(--ink);border-color:var(--ink);color:var(--inv);font-size:13px;font-weight:550;padding:9px 16px;border-radius:10px}
button.primary:hover{background:var(--ink-hi);border-color:var(--ink-hi)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:10px;margin:14px 0 16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:13px 15px 14px;box-shadow:var(--sh1)}
.card .l{font-size:11px;font-weight:600;letter-spacing:.07em;text-transform:uppercase;color:var(--ink3)}
.card .v{font-size:26px;font-weight:650;letter-spacing:-.02em;line-height:1.15;margin-top:4px;font-variant-numeric:tabular-nums}
.card .v .of{font-size:13px;font-weight:500;letter-spacing:0;color:var(--ink3)}
.row{background:var(--card);border:1px solid var(--line);border-left:3px solid var(--ctl);border-radius:var(--r2);padding:14px 18px 13px 16px;margin-bottom:10px;box-shadow:var(--sh1);transition:box-shadow .18s ease,border-color .18s ease}
.row:hover{box-shadow:var(--sh2)}
.row.vclear{border-left-color:var(--ok-line)}
.row.vflag{border-left-color:var(--bad-fg)}
.row.vskip{border-left-color:var(--warn-fg)}
.row.vgate{border-left-color:var(--acc-fg)}
.row.vtied{border-left-color:var(--acc-line)}
.row.vvtied{border-left-color:var(--acc-line)}
.rh{display:flex;align-items:baseline;gap:9px;flex-wrap:wrap}
.doc{font-size:15px;font-weight:600;flex:1;min-width:150px}
.amt{font-size:15px;font-weight:650;font-variant-numeric:tabular-nums}
.ven{font-size:12.5px;color:var(--ink2);margin:5px 0 0}
.vlab{font-weight:650;letter-spacing:.07em;text-transform:uppercase}
.head{font-size:14px;font-weight:500;margin:8px 0 0;max-width:90ch}
ul.f{margin:6px 0 0;padding-left:16px;font-size:12.5px;color:var(--ink2);line-height:1.6;font-variant-numeric:tabular-nums;max-width:90ch}
ul.f li{margin:1px 0}
.po{font-size:12.5px;color:var(--ink2);background:var(--surf);border-left:2px solid transparent;padding:9px 13px;border-radius:8px;margin:10px 0 0;font-variant-numeric:tabular-nums}
.pwarn{margin:9px 0 0;padding-top:9px;border-top:1px solid var(--warn-line);color:var(--warn-fg)}
.pwarn .lbl{display:block;font-weight:650;letter-spacing:.07em;text-transform:uppercase;margin-bottom:2px}
.pwarn .txt{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.pwarn .txt.open{display:block}
.att{color:var(--ink3)}
.pwarn .more{font-weight:500;font-size:11.5px;line-height:1.2;font-family:inherit;background:none;border:0;padding:4px 0 0;color:var(--warn-fg);text-decoration:underline;cursor:pointer}
.det{font-size:13px;color:var(--ink2);line-height:1.7;margin:10px 0 0;display:none}
.acts{display:flex;gap:8px;align-items:center;margin-top:11px;padding-top:10px;border-top:1px solid var(--line);flex-wrap:wrap}
.acts a{font-size:12.5px;color:var(--ink2);text-decoration:none}
.acts a:hover{color:var(--ink);text-decoration:underline}
button{font-weight:500;font-size:12.5px;line-height:1.2;font-family:inherit;padding:7px 13px;background:transparent;border:1px solid var(--ctl);border-radius:var(--r);color:var(--ink);cursor:pointer;transition:background .15s ease,border-color .15s ease,color .15s ease}
button:hover{background:var(--sunk);border-color:var(--ctl2)}
button:focus-visible{outline:2px solid var(--acc-fg);outline-offset:2px}
button.acc{border-color:var(--acc-line);color:var(--acc-fg)}
button.acc:hover{background:var(--acc-bg);border-color:var(--acc-fg)}
input[type=text]{width:100%;font-weight:400;font-size:13px;font-family:inherit;padding:8px 11px;border:1px solid var(--ctl);border-radius:var(--r);margin-top:10px;background:var(--card);color:var(--ink)}
input[type=text]:focus{border-color:var(--acc-fg);outline:2px solid var(--acc-bg)}
a{color:var(--acc-fg);text-decoration:none;font-size:12.5px}
a:hover{text-decoration:underline}
.topright{display:flex;align-items:center;gap:10px;flex-wrap:wrap;justify-content:flex-end}
.note{font-size:12.5px;color:var(--ink3);margin:6px 0 0}
.empty{text-align:center;padding:42px 20px;color:var(--ink2);font-size:14px;background:var(--card);border:1px dashed var(--ctl);border-radius:var(--r2)}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.seclead{font-size:12.5px;color:var(--ink3);margin:4px 0 10px}
.toolbar{display:flex;gap:8px 10px;align-items:center;flex-wrap:wrap;background:var(--card);border:1px solid var(--line);border-radius:var(--r2);padding:11px 13px;margin:16px 0 0;box-shadow:var(--sh1)}
.fgrp{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;flex:0 0 auto}
.tbl{font-size:12px;font-weight:550;color:var(--ink3)}
select{font-weight:500;font-size:12.5px;line-height:1.2;font-family:inherit;padding:7px 26px 7px 10px;border:1px solid var(--ctl);border-radius:var(--r);background:var(--card) url("data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M2.5 4.5L6 8l3.5-3.5' fill='none' stroke='%235f5e5a' stroke-width='1.4'/%3E%3C/svg%3E") no-repeat right 8px center/11px;color:var(--ink);cursor:pointer;-webkit-appearance:none;appearance:none;transition:border-color .15s ease}
select:hover{border-color:var(--ctl2)}
select.act{border-color:var(--acc-line);background-color:var(--acc-bg);color:var(--acc-fg)}
input.search{width:auto;flex:1;min-width:130px;margin-top:0;font-size:12.5px;padding:7px 11px}
.chip{font-size:12px;font-weight:550;padding:5px 12px;border-radius:999px;background:var(--sunk);color:var(--ink2);cursor:pointer;border:1px solid transparent;transition:background .15s ease,color .15s ease}
.chip:hover{background:var(--ctl-on)}
.chip.on{background:var(--acc-bg);color:var(--acc-fg);border-color:var(--acc-line)}
.hid{font-size:12.5px;color:var(--warn-fg);margin:9px 0 0}
.hl{font-size:11.5px;font-weight:600;line-height:1.5;padding:1px 8px;border-radius:999px;white-space:nowrap}
.hl.new{background:var(--acc-bg);color:var(--acc-fg)}
.hl.chg{box-shadow:inset 0 0 0 1px var(--acc-line);color:var(--acc-fg)}
.hl.same{color:var(--ink3);font-weight:500;padding:0}
.since b{font-weight:650;font-variant-numeric:tabular-nums}
.sg{background:var(--card);border:1px solid var(--line);border-left:3px solid var(--warn-fg);border-radius:var(--r2);box-shadow:var(--sh1);overflow:hidden}
.sg details+details{border-top:1px solid var(--line)}
.sg summary{display:flex;align-items:baseline;gap:9px;padding:11px 16px;cursor:pointer;font-size:14px;font-weight:550;list-style:none}
.sg summary::-webkit-details-marker{display:none}
.sg summary::before{content:"\25B8";color:var(--ink3)}
.sg details[open] summary::before{content:"\25BE"}
.sg summary .n{margin-left:auto;font-weight:650;font-variant-numeric:tabular-nums}
.si{padding:9px 16px 10px 32px;border-top:1px dashed var(--line)}
.si .doc,.si .amt{font-size:13.5px}
.si .note{margin:2px 0 0}
.wrap{position:relative}
#bandsen{position:absolute;top:0;left:0;width:1px;height:100%;pointer-events:none}
#bandsen i{display:block;width:1px}
#floathdr{position:absolute;left:0;right:0;z-index:6;display:none}
.floatbar{display:flex;align-items:center;gap:10px;background:var(--card);border:1px solid var(--line);border-radius:var(--r2);padding:9px 13px;box-shadow:var(--sh2)}
.floatbar .fc{font-size:12.5px;color:var(--ink2);font-variant-numeric:tabular-nums;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.floatbar .fsp{flex:1;min-width:8px}
.floatbar button{white-space:nowrap}
@media (prefers-color-scheme:dark){:root{--ink:#eceae4;--ink2:#a6a49d;--ink3:#9a978d;--line:#35342f;--bg:#191816;--card:#22201d;--surf:#272521;--sunk:#2d2a26;--ctl:#46433d;--ctl2:#6b6860;--ctl-on:#37342e;--inv:#191816;--ink-hi:#ffffff;--ok-bg:#16301d;--ok-fg:#79c78c;--ok-line:#2b5436;--bad-bg:#381d1b;--bad-fg:#ef8b84;--bad-line:#61302c;--warn-bg:#31260f;--warn-fg:#dfb25e;--warn-line:#57431e;--acc-bg:#16283c;--acc-fg:#7db3ed;--acc-line:#2a4868;--sh1:0 1px 2px rgba(0,0,0,.25),0 4px 14px rgba(0,0,0,.28);--sh2:0 2px 6px rgba(0,0,0,.3),0 10px 28px rgba(0,0,0,.38);--sh3:0 -1px 6px rgba(0,0,0,.25),0 12px 34px rgba(0,0,0,.5);--ring:rgba(255,255,255,.07)}
select{background-image:url("data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M2.5 4.5L6 8l3.5-3.5' fill='none' stroke='%23a6a49d' stroke-width='1.4'/%3E%3C/svg%3E")}
}
</style>
</head>
<body>
<div class="wrap">
<h2 class="sr">Procore open items dashboard. Every item awaiting Shivam's workflow response is listed with the verdict from the last review. Items he cannot respond to are filtered out. The page is a read-only review; it carries no response controls.</h2>

<div class="top">
  <div>
    <h1>Procore open items</h1>
    <p class="sub" id="sub">…</p>
  </div>
  <div class="topright">
    <span class="pill" id="conn" style="background:var(--warn-bg);color:var(--warn-fg)">Snapshot</span>
    <button class="primary" onclick="sendRun()">Re-check Procore now ↗</button>
  </div>
</div>
<p class="fresh" id="freshtext"></p>

<div class="cards" id="cards"></div>

<div class="toolbar">
  <span class="fgrp"><span class="tbl">Sort</span>
    <select id="fSort" onchange="setView('sort',this.value)">
      <option value="newest">Newest first — latest deadline</option>
      <option value="oldest">Oldest first — most overdue</option>
      <option value="amtDesc">$ descending</option>
      <option value="amtAsc">$ ascending</option>
      <option value="doc">Item #</option>
    </select></span>
  <span class="fgrp"><span class="tbl">Campus</span>
    <select id="fCampus" onchange="setView('campus',this.value)"></select></span>
  <span class="fgrp"><span class="tbl">Building</span>
    <select id="fBldg" onchange="setView('bldg',this.value)"></select></span>
  <span class="fgrp"><span class="tbl">Type</span>
    <select id="fType" onchange="setView('type',this.value)"></select></span>
  <input class="search" id="fQ" type="text" placeholder="Search title, vendor, id…" oninput="setView('q',this.value)">
  <span class="chip" id="fReset" onclick="resetView()">Reset</span>
</div>

<div id="bandsen" aria-hidden="true"></div>
<div id="floathdr" aria-hidden="true"></div>

<div id="rows"></div>
<div id="tiedwrap"></div>
<div id="vtiedwrap"></div>
<div id="ungatedwrap"></div>
<div id="skipwrap"></div>

<div class="freshbox" style="margin-top:24px">
  <div class="freshtext">Verdicts are written by the procore-open-items-review skill. Procore has no MCP connector, so this page cannot re-query the queue by itself — a re-check runs the review again through the browser and republishes this page.</div>
  <button class="primary" onclick="sendRun()">Re-check Procore now ↗</button>
</div>
</div>

<script>
var REVIEW=/*__REVIEW_DATA__*/{"lastRun":"","lastRunISO":"","suppressed":0,"config":{},"items":[]}/*__END__*/;
</script>
<script>
var CO=(REVIEW.config&&REVIEW.config.company)||"";
var ICR_TOOL=(REVIEW.config&&REVIEW.config.icrToolId)||"";

REVIEW.items.forEach(function(i){
  if(!i.campus && i.projLabel){var p=String(i.projLabel).split(" \u00b7 ");i.campus=p[0];i.bldg=p[1]||"Campus-wide"}
  if(!i.bldg)i.bldg="Campus-wide";
  if(!i.campus)i.campus="";
  if(!i.projLabel)i.projLabel=(i.campus+" \u00b7 "+i.bldg).replace(/^ \u00b7 | \u00b7 $/,"");
  if(!i.resp)i.resp=[];
  if(!i.facts)i.facts=[];
});


var skipOpen={};

var VKEY="pc_view_v3", OLDVKEY="pc_view_v2";
var DEFV={sort:"newest",campus:"all",bldg:"all",type:"all",q:""};
var view=Object.assign({},DEFV);
try{
  var sv=JSON.parse(localStorage.getItem(VKEY)||"null");
  if(!sv){var old=JSON.parse(localStorage.getItem(OLDVKEY)||"null");
          if(old){sv=Object.assign({},old); delete sv.sort}}
  if(sv)view=Object.assign(view,sv);
}catch(e){}
function saveView(){try{localStorage.setItem(VKEY,JSON.stringify(view))}catch(e){}}
function setView(k,v){
  view[k]=v;
  if(k==="campus")view.bldg="all";
  saveView(); render();
  if(k==="q"){var e=document.getElementById("fQ"); if(e){e.focus(); e.setSelectionRange(e.value.length,e.value.length)}}
}
function resetView(){view=Object.assign({},DEFV);saveView();render()}
function viewActive(){return view.campus!=="all"||view.bldg!=="all"||view.type!=="all"||!!view.q}

function bldgRank(b){
  if(b==="Campus-wide")return 0;
  if(/(\d+)\s*$/.test(b))return 10+parseInt(RegExp.$1,10);
  return 99;
}
function docNum(d){var m=String(d).match(/(\d+)/);return m?parseInt(m[1],10):0}

function applyView(list){
  var q=(view.q||"").toLowerCase().trim();
  var out=list.filter(function(i){
    if(view.campus!=="all" && i.campus!==view.campus)return false;
    if(view.bldg!=="all"   && i.bldg!==view.bldg)return false;
    if(view.type!=="all"   && i.type!==view.type)return false;
    if(q){
      var hay=(i.doc+" "+i.vendor+" "+i.projLabel+" "+i.type+" "+i.id+" "+i.head).toLowerCase();
      if(hay.indexOf(q)<0)return false;
    }
    return true;
  });
  var s=view.sort;
  out.sort(function(a,b){
    var ad=daysSince(a.due), bd=daysSince(b.due);
    function bydate(oldestFirst){
      if(ad==null&&bd==null)return 0;
      if(ad==null)return 1;
      if(bd==null)return -1;
      return oldestFirst?bd-ad:ad-bd;
    }
    switch(s){
      case "oldest":  return bydate(true) || docNum(a.doc)-docNum(b.doc);
      case "amtDesc": return (b.amt||0)-(a.amt||0);
      case "amtAsc":  return (a.amt||0)-(b.amt||0);
      case "doc":     return a.type.localeCompare(b.type) || docNum(a.doc)-docNum(b.doc) ||
                             a.doc.localeCompare(b.doc,undefined,{numeric:true});
      default:        return bydate(false) || docNum(b.doc)-docNum(a.doc);
    }
  });
  return out;
}

function fillFilters(all){
  function counts(arr,key){var o={};arr.forEach(function(i){o[i[key]]=(o[i[key]]||0)+1});return o}
  function opts(vals,cts,cur){
    return '<option value="all">All</option>'+vals.map(function(v){
      return '<option value="'+esc(v)+'"'+(v===cur?' selected':'')+'>'+esc(v)+' ('+cts[v]+')</option>'}).join("");
  }
  var camps=[]; all.forEach(function(i){if(camps.indexOf(i.campus)<0)camps.push(i.campus)}); camps.sort();
  var cSel=document.getElementById("fCampus");
  cSel.innerHTML=opts(camps,counts(all,"campus"),view.campus);
  if(camps.indexOf(view.campus)<0 && view.campus!=="all"){view.campus="all";cSel.value="all"}

  var scope = view.campus==="all" ? all : all.filter(function(i){return i.campus===view.campus});
  var blds=[]; scope.forEach(function(i){if(blds.indexOf(i.bldg)<0)blds.push(i.bldg)});
  blds.sort(function(a,b){return bldgRank(a)-bldgRank(b)});
  var bSel=document.getElementById("fBldg");
  bSel.innerHTML=opts(blds,counts(scope,"bldg"),view.bldg);
  if(blds.indexOf(view.bldg)<0 && view.bldg!=="all"){view.bldg="all";bSel.value="all"}

  var tScope = scope.filter(function(i){return view.bldg==="all"||i.bldg===view.bldg});
  var types=[]; tScope.forEach(function(i){if(types.indexOf(i.type)<0)types.push(i.type)}); types.sort();
  var tSel=document.getElementById("fType");
  tSel.innerHTML=opts(types,counts(tScope,"type"),view.type);
  if(types.indexOf(view.type)<0 && view.type!=="all"){view.type="all";tSel.value="all"}

  document.getElementById("fSort").value=view.sort;
  var qEl=document.getElementById("fQ"); if(qEl.value!==view.q)qEl.value=view.q;
  cSel.className=view.campus!=="all"?"act":"";
  bSel.className=view.bldg!=="all"?"act":"";
  tSel.className=view.type!=="all"?"act":"";
  document.getElementById("fReset").className="chip"+(viewActive()||view.sort!==DEFV.sort?" on":"");
}

function money(n){return n==null?"—":Math.abs(n).toLocaleString("en-US",{style:"currency",currency:"USD",minimumFractionDigits:2})}
function compactMoney(n){
  n=Math.abs(n||0);
  if(n<1000)return "$"+Math.round(n);
  var k=Math.round(n/1000);
  if(k>=1000)return "$"+(Math.round(n/1e5)/10)+"m";
  return "$"+k.toLocaleString()+"k";
}
function esc(s){return String(s==null?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")}
function daysSince(iso){if(!iso)return null;var p=iso.split("-");var d=new Date(+p[0],+p[1]-1,+p[2]);return Math.floor((Date.now()-d.getTime())/86400000)}
function dueText(a){return a>0?a+" days ago":a<0?"in "+(-a)+" days":"today"}
function ageOfRun(){var t=new Date(REVIEW.lastRunISO).getTime();if(isNaN(t))return null;return Math.max(0,Math.round((Date.now()-t)/60000))}
function ageText(){var m=ageOfRun();if(m==null)return "";
  if(m<2)return "just now"; if(m<60)return m+" minutes ago";
  var h=Math.round(m/60); if(h<24)return h+" hour"+(h>1?"s":"")+" ago";
  var d=Math.round(h/24); return d+" day"+(d>1?"s":"")+" ago";}
var HIST_MONTHS=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
function histDate(iso){var p=String(iso||"").split("-");
  return p.length===3&&HIST_MONTHS[+p[1]-1]?HIST_MONTHS[+p[1]-1]+" "+(+p[2]):""}
function histDays(iso){var p=String(iso||"").split("-");if(p.length!==3)return null;
  var t=new Date();
  return Math.max(0,Math.round((Date.UTC(t.getFullYear(),t.getMonth(),t.getDate())-Date.UTC(+p[0],+p[1]-1,+p[2]))/86400000))}
function histSince(it,col){
  var h=it.hist, d=h&&h.since?histDate(h.since):"", n=d?histDays(h.since):null;
  if(n==null)return "";
  return '<span class="since" style="color:'+col+'"> since '+(h.atLeast?'at least ':'')+d+' · <b>'+n+(h.atLeast?'+':'')+
    (n===1&&!h.atLeast?' day':' days')+'</b></span>';
}
function histChange(it,sinceShown){
  var h=it.hist;
  if(!h)return "";
  if(h.k==="new")return '<span class="hl new">New</span>';
  if(h.k==="chg")return '<span class="hl chg">Changed</span>'+(h.was?' '+esc(h.was):'');
  return sinceShown?"":'<span class="hl same">Unchanged since last review</span>';
}
function histTail(items){
  if(REVIEW.firstRun)return "First review: labels start with the next run.";
  var n=0,c=0;
  items.forEach(function(i){if(i.hist){if(i.hist.k==="new")n++;else if(i.hist.k==="chg")c++}});
  return (n||c)?n+" new, "+c+" changed since last review":"Nothing new or changed since last review";
}
function nav(a){
  if(window.openLink){try{window.openLink(a.href);return false}catch(e){}}
  return true
}
function recUrl(it){
  if((it.kind==="inv"||it.kind==="cco")&&!it.cid)return "";
  if(it.kind==="inv")return "https://app.procore.com/webclients/host/companies/"+CO+"/projects/"+it.pid+"/tools/invoicing/requisitions/"+it.cid+"/"+it.id;
  if(it.kind==="cco")return "https://app.procore.com/"+it.pid+"/project/commitments/purchase_order_contracts/"+it.cid+"/change_orders/commitment_contract_change_orders/"+it.id;
  if(it.kind==="com")return "https://app.procore.com/"+it.pid+"/project/commitments/"+(it.wf==="WorkOrderContract"?"work_order_contracts":"purchase_order_contracts")+"/"+it.id;
  var tid = it.toolId || ICR_TOOL;
  if(!tid) return "";
  return "https://app.procore.com/webclients/host/companies/"+CO+"/projects/"+it.pid+"/tools/generic-tool/details/"+it.id+"?tool_id="+tid;
}

var STALE_NOTE=" — this snapshot is getting old. Procore may have moved on; re-check before acting on anything below.";
function freshTick(){
  var stale=isStale();
  var ft=document.getElementById("freshtext");
  ft.className="fresh"+(stale?" stale":"");
  ft.innerHTML='Reviewed '+ageText()+' \u00b7 '+esc(REVIEW.lastRun)+(window.__histTail?' · '+esc(window.__histTail):'')+(stale?STALE_NOTE:'');
  var conn=document.getElementById("conn");
  conn.textContent=stale?"Snapshot \u00b7 "+ageText():"Snapshot \u00b7 fresh";
  conn.style.background=stale?"var(--bad-bg)":"var(--ok-bg)";
  conn.style.color=stale?"var(--bad-fg)":"var(--ok-fg)";
}
function isStale(){var m=ageOfRun();return m!=null&&m>180}
function trimMores(){
  var t=document.querySelectorAll(".pwarn .txt");
  for(var i=0;i<t.length;i++){
    var b=t[i].parentNode.querySelector(".more");
    if(b)b.style.display=(t[i].scrollHeight>t[i].clientHeight+1)?"":"none";
  }
}
function render(){
  var all=REVIEW.items;
  var ready=all.filter(function(i){return i.verdict==="clear"||i.verdict==="flagged"});
  var tied=all.filter(function(i){return i.verdict==="tied"});
  var vtied=all.filter(function(i){return i.verdict==="vendor-tied"});
  var ungated=all.filter(function(i){return i.verdict==="ungated"});
  var skipped=all.filter(function(i){return i.verdict==="skipped"});

  var clear=ready.filter(function(i){return i.verdict==="clear"}).length;
  var flagged=ready.filter(function(i){return i.verdict==="flagged"}).length;
  var decidable=ready.concat(tied);
  var value=decidable.reduce(function(s,i){return s+(i.amt||0)},0);
  var ages=all.map(function(i){return daysSince(i.due)}).filter(function(a){return a!=null});
  var oldest=ages.length?Math.max.apply(null,ages):0;

  document.getElementById("sub").textContent =
    all.length+" awaiting your response · "+REVIEW.suppressed+" suppressed because you cannot respond to them";

  freshTick();


  fillFilters(all);

  var vReady=applyView(ready), vTied=applyView(tied), vVtied=applyView(vtied), vUngated=applyView(ungated), vSkipped=applyView(skipped);
  var shown=vReady.length+vTied.length+vVtied.length+vUngated.length+vSkipped.length, hidden=all.length-shown;
  window.__histTail=histTail(vReady.concat(vTied,vVtied,vUngated,vSkipped));
  freshTick();
  function cnt(v,t){return ofTotal(v.length,t.length)}

  var vClear=vReady.filter(function(i){return i.verdict==="clear"}).length;
  var vFlagged=vReady.filter(function(i){return i.verdict==="flagged"}).length;
  var vDecidable=vReady.concat(vTied);
  var vValue=vDecidable.reduce(function(s,i){return s+(i.amt||0)},0);

  window.__vsum=(hidden>0?shown+" of "+all.length+" shown":all.length+" awaiting you")+
                (vFlagged?" · "+vFlagged+" flagged":"");

  document.getElementById("cards").innerHTML=
    cd("Clear",ofTotal(vClear,clear),"var(--ok-fg)")+
    cd("Flagged",ofTotal(vFlagged,flagged),"var(--bad-fg)")+
    cd("Ties out",cnt(vTied,tied),"var(--acc-fg)")+
    cd("Vendor tied",cnt(vVtied,vtied),"var(--acc-fg)")+
    cd("Gate unknown",cnt(vUngated,ungated),"var(--acc-fg)")+
    cd("Skipped",cnt(vSkipped,skipped),"var(--warn-fg)")+
    cd("Decidable",ofTotal(compactMoney(vValue),compactMoney(value)));

  document.getElementById("rows").innerHTML =
    (hidden>0 ? '<p class="hid">'+hidden+' item'+(hidden>1?'s':'')+' hidden by the current filter. <a href="#" onclick="resetView();return false">Show everything</a></p>' : '')+
    (vReady.length
      ? vReady.map(function(i){return itemRow(i)}).join("")
      : '<div class="empty">'+(viewActive()?"No decidable items match this filter.":"Nothing ready to decide.")+'</div>');

  floatPaint();

  document.getElementById("tiedwrap").innerHTML = vTied.length
    ? '<h2>Ties out — one field blank in Procore ('+cnt(vTied,tied)+')</h2>'+
      '<p class="seclead">Support was read and the figures tie. One field is still blank in Procore. Not an approval — the response is still yours to make.</p>'+
      vTied.map(function(i){return itemRow(i)}).join("")
    : "";

  document.getElementById("vtiedwrap").innerHTML = vVtied.length
    ? '<h2>Vendor tied — accepted cost and Cost Impact blank ('+cnt(vVtied,vtied)+')</h2>'+
      '<p class="seclead">Vendor Proposed matches the attached proposal total. The accepted cost and Cost Impact are blank, so no approved figure was checked. Not an approval — the response is still yours to make.</p>'+
      vVtied.map(function(i){return itemRow(i)}).join("")
    : "";

  document.getElementById("ungatedwrap").innerHTML = vUngated.length
    ? '<h2>Gate unresolved ('+cnt(vUngated,ungated)+')</h2>'+
      '<p class="seclead">The arithmetic on these checks out, but Procore will not answer whether you are a responder, so their step and due date could not be read. Everything else was reviewed.</p>'+
      vUngated.map(function(i){return itemRow(i)}).join("")
    : "";

  document.getElementById("skipwrap").innerHTML = (vSkipped.length||!viewActive())
    ? '<h2>Not ready for review ('+cnt(vSkipped,skipped)+')</h2>'+
      '<p class="seclead">Not approved, not rejected. These sit on your gate step with no cost value, no attachment, or both. Rejecting sends them back for the cost information the step asks for. Grouped by cause.</p>'+
      skipGroups(vSkipped,skipped)
    : "";
  trimMores();
}
function ofTotal(v,t){return String(v)===String(t)?String(t)
  :v+'<span class="of"> of '+t+'</span>'}
function cd(l,v,col){return '<div class="card"><div class="l">'+l+'</div><div class="v"'+(col?' style="color:'+col+'"':'')+'>'+v+'</div></div>'}
function byId(id){for(var i=0;i<REVIEW.items.length;i++){if(REVIEW.items[i].id===String(id))return REVIEW.items[i]}return null}

function itemRow(it){
  var cls="row";
  var a=daysSince(it.due);
  var vcls,vtxt,vcol;
  if(it.verdict==="flagged"){vcls="vflag";vtxt="Flagged";vcol="var(--bad-fg)"}
  else if(it.verdict==="skipped"){vcls="vskip";vtxt="Skipped";vcol="var(--warn-fg)"}
  else if(it.verdict==="ungated"){vcls="vgate";vtxt="Gate unknown";vcol="var(--acc-fg)"}
  else if(it.verdict==="tied"){vcls="vtied";vtxt="Ties out";vcol="var(--acc-fg)"}
  else if(it.verdict==="vendor-tied"){vcls="vvtied";vtxt="Vendor tied";vcol="var(--acc-fg)"}
  else{vcls="vclear";vtxt="Clear";vcol="var(--ok-fg)"}
  var sn=it.hist?histSince(it,vcol):"", cl=it.hist?histChange(it,!!sn):"";
  var vlab='<span class="vlab" style="color:'+vcol+'">'+vtxt+'</span>'+sn+' · '+(cl?cl+' · ':'');

  var h='<div class="'+cls+' '+vcls+'" id="row'+it.id+'">'+
   '<div class="rh">'+
   '<span class="doc">'+esc(it.type)+' · '+esc(it.doc)+'</span>'+
   '<span class="amt">'+money(it.amt)+'</span></div>'+
   '<p class="ven">'+vlab+esc(it.projLabel)+' · '+esc(it.vendor)+
     (a!=null?' <span style="color:'+(a>30?"var(--bad-fg)":a>7?"var(--warn-fg)":"var(--ink3)")+'">· step due '+esc(it.due)+', '+dueText(a)+'</span>':'')+'</p>'+
   '<p class="head">'+esc(it.head)+'</p>'+
   '<ul class="f">'+(it.facts||[]).map(function(f){return '<li>'+esc(f)+'</li>'}).join("")+'</ul>'+
   '<div class="po">'+esc(it.po)+
   (it.poWarn?'<div class="pwarn"><span class="lbl">Worth clearing separately</span>'+
    '<span class="txt" id="pw'+it.id+'">'+esc(it.poWarn)+'</span>'+
    '<button class="more" onclick="pwtog(\''+it.id+'\',this)">more</button></div>':'')+'</div>'+
   '<p class="det" id="det'+it.id+'">'+esc(it.detail)+
    (it.dcut?' <a href="#" onclick="fullDetail(\''+it.id+'\');return false">Full detail ↗</a>':'')+
    (it.att?'<br><span class="att">Read: '+esc(it.att)+'</span>':'')+
    (it.carried?'<br><span class="att">Carried forward, not re-read: '+esc(it.carried)+'</span>':'')+'</p>'+
   '<div class="acts">';

  if(it.verdict==="ungated"){
    h+='<button class="acc" onclick="resolveGate(\''+it.id+'\')">Resolve the gate on this ↗</button>'+
       '<button class="acc" onclick="reviewSupport(\''+it.id+'\')">Read the attached PCIs ↗</button>';
  }

  h+='<span style="flex:1"></span>'+
     '<a href="#" onclick="tog(\''+it.id+'\',this);return false">Show detail</a>'+
     (recUrl(it)
        ? '<a href="'+recUrl(it)+'" target="_blank" rel="noopener" onclick="return nav(this)">Open in Procore</a>'
        : '<span style="color:var(--ink3)" title="The record URL cannot be built: no custom tool is mapped for this subtype, or the commitment id is blank. Fixing the config or the log entry restores the link.">no record link</span>')+'</div>';
  return h+'</div>';
}

var SKIP_CAUSES=[["cost-blank","Accepted cost is blank in Procore"],
  ["no-support","No support attached"],
  ["support-unread","Support could not be read","Scanned, expired, unsupported, timed out, read failed, partly read or download needed"],
  ["no-folder","Support not read: no folder connected"],
  ["not-mapped","Cost field not mapped in setup"],
  ["proposed-mismatch","Vendor Proposed does not match the proposal"],
  ["not-added-up","Commitment could not be added up"],
  ["check-not-run","A check could not run"],
  ["other","Other"]];
function skipCause(i){for(var k=0;k<SKIP_CAUSES.length;k++)if(SKIP_CAUSES[k][0]===i.cause)return SKIP_CAUSES[k][0];return "other"}
function skipLine(it,oneHead){
  var sn=histSince(it,"var(--warn-fg)"), cl=histChange(it,!!sn);
  var lab=(sn?'<span class="vlab" style="color:var(--warn-fg)">Skipped</span>'+sn+' · ':'')+(cl?cl+' · ':'');
  var more=it.att||it.carried, url=recUrl(it);
  return '<div class="si" id="row'+it.id+'"><div class="rh"><span class="doc">'+esc(it.type)+' · '+esc(it.doc)+'</span>'+
    '<span class="amt">'+money(it.amt)+'</span></div>'+
    '<p class="ven">'+lab+esc(it.projLabel)+' · '+esc(it.vendor)+
    (more?' · <a href="#" onclick="tog(\''+it.id+'\',this);return false">Show detail</a>':'')+
    (url?' · <a href="'+url+'" target="_blank" rel="noopener" onclick="return nav(this)">Open in Procore</a>':'')+'</p>'+
    (oneHead?'':'<p class="note">'+esc(it.head)+'</p>')+
    (more?'<p class="det" id="det'+it.id+'">'+
      (it.att?'<span class="att">Read: '+esc(it.att)+'</span>':'')+(it.att&&it.carried?'<br>':'')+
      (it.carried?'<span class="att">Carried forward, not re-read: '+esc(it.carried)+'</span>':'')+'</p>':'')+'</div>';
}
function skipGroups(list,all){
  var groups=SKIP_CAUSES.map(function(c,ix){
    return{key:c[0],label:c[1],tip:c[2],ix:ix,
      items:list.filter(function(i){return skipCause(i)===c[0]}),
      total:all.filter(function(i){return skipCause(i)===c[0]}).length}
  }).filter(function(g){return g.items.length});
  groups.sort(function(a,b){
    if(a.key==="other"||b.key==="other")return a.key==="other"?1:-1;
    return b.items.length-a.items.length||a.ix-b.ix});
  return '<div class="sg" id="skip-groups">'+groups.map(function(g){
    var nn=g.items.filter(function(i){return i.hist&&i.hist.k==="new"}).length;
    var heads={};g.items.forEach(function(i){heads[i.head]=1});
    var hk=Object.keys(heads), one=hk.length===1&&hk[0]&&g.key!=="other";
    return '<details'+(skipOpen[g.key]||view.q?' open':'')+' id="g-'+g.key+'" ontoggle="skTog(\''+g.key+'\',this.open)">'+
      '<summary><span'+(g.tip?' title="'+esc(g.tip)+'"':'')+'>'+esc(g.label)+'</span>'+(nn?' <span class="hl new">'+nn+' new</span>':'')+
      '<span class="n">'+ofTotal(g.items.length,g.total)+'</span></summary>'+
      (one?'<p class="si note">'+esc(hk[0])+'</p>':'')+
      g.items.map(function(i){return skipLine(i,one)}).join("")+'</details>';
  }).join("")+'</div>';
}
function pwtog(id,btn){var t=document.getElementById("pw"+id);if(!t)return;
  var open=t.className.indexOf("open")>=0;
  t.className=open?"txt":"txt open";btn.textContent=open?"more":"less"}
function tog(id,btn){var d=document.getElementById("det"+id);var open=d.style.display==="block";d.style.display=open?"none":"block";btn.textContent=open?"Show detail":"Hide detail"}
function skTog(key,open){if(open)skipOpen[key]=1;else delete skipOpen[key]}
function fullDetail(id){var it=byId(id);
  say("Show me the full detail text for Procore item "+it.doc+" (id "+it.id+") exactly as it is written in the review log. Read-only: quote it and change nothing.")}
function sendRun(){say("Re-run my Procore open items review now.")}
function resolveGate(id){var it=byId(id);
  say("Resolve the workflow gate for Procore change order package "+it.doc+" (package id "+it.id+", project id "+it.pid+", commitment "+it.cid+"). The workflow is not attached to the package, which is why ChangeOrderPackage returns a 400. Fetch the change order package record for project "+it.pid+" and read line_items[].holder.id - that is the commitment change order id the workflow hangs off. Dedupe it across the lines: exactly one id is the answer; several means the package spans several change orders, so report the ids and leave it ungated rather than picking one; none means fall back to opening the commitment_contract_change_orders URL for the package id and noting the id it redirects to. Then query workflows/instances for project "+it.pid+" with filters[workflowable_object_type]=CommitmentChangeOrder and filters[workflowable_object_id] set to that change order id, page=1, view=action_card. Save the id as wfId on the item in the log so the dashboard can compose it, and update the dashboard with can_respond, the step name, due date and available responses. Never query with the package id. Do not click Respond.");}
function reviewSupport(id){var it=byId(id);
  say("Read every PCI attached to Procore change order package "+it.doc+" (id "+it.id+", project id "+it.pid+"), tie each one to a line item, confirm the PCI totals sum to the package grand total, and flag any line without support or any PCI without a line. Then update the dashboard. Do not respond to the item.");}
function say(t){if(window.sendPrompt)window.sendPrompt(t)}

var BAND_TILE=100, BAND_MIN=140, bandSeen=new Map(), bandIO=null, bandH=-1;

function bandBuild(){
  var sen=document.getElementById("bandsen");
  if(!sen||!window.IntersectionObserver)return;
  var h=sen.clientHeight;
  if(h===bandH)return;
  bandH=h;
  if(bandIO)bandIO.disconnect();
  bandSeen.clear();
  sen.innerHTML="";
  var n=Math.max(1,Math.ceil(h/BAND_TILE));
  for(var k=0;k<n;k++){
    var t=document.createElement("i");
    t.style.height=(k===n-1?Math.max(1,h-k*BAND_TILE):BAND_TILE)+"px";
    sen.appendChild(t);
  }
  var th=[]; for(var i=0;i<=20;i++)th.push(i/20);
  bandIO=new IntersectionObserver(bandSaw,{threshold:th});
  for(var j=0;j<sen.children.length;j++)bandIO.observe(sen.children[j]);
}

function bandSaw(es){
  es.forEach(function(e){
    if(e.isIntersecting&&e.intersectionRect.height>0)bandSeen.set(e.target,e.intersectionRect);
    else bandSeen.delete(e.target);
  });
  var top=Infinity,bot=-Infinity;
  bandSeen.forEach(function(r){if(r.top<top)top=r.top; if(r.bottom>bot)bot=r.bottom});
  bandPlace(top===Infinity?null:top,bot);
}

function bandPlace(top,bot){
  var fh=document.getElementById("floathdr"), tb=document.querySelector(".toolbar"),
      wrap=document.querySelector(".wrap");
  if(!fh||!tb||!wrap)return;
  if(top==null||bot-top<BAND_MIN){fh.style.display="none";return}
  if(tb.getBoundingClientRect().bottom>=top){fh.style.display="none";return}
  fh.style.top=Math.round(top-wrap.getBoundingClientRect().top+10)+"px";
  fh.style.display="block";
}

function toFilters(){
  var t=document.querySelector(".toolbar");
  if(t)t.scrollIntoView({block:"start"});
}

function floatPaint(){
  var fh=document.getElementById("floathdr");
  if(!fh)return;
  fh.innerHTML='<div class="floatbar">'+
    '<span class="fc">'+esc(window.__vsum||"")+'</span>'+
    '<span class="fsp"></span>'+
    '<button tabindex="-1" onclick="toFilters()">Filters ↑</button></div>';
}

if(window.ResizeObserver){
  new ResizeObserver(function(){bandBuild()}).observe(document.querySelector(".wrap"));
} else { bandBuild(); }
render();
setInterval(freshTick, 60000);
function dashProbe(){window.__dashOK=!!getComputedStyle(document.documentElement).getPropertyValue("--dash-css").trim();return window.__dashOK}
if(!dashProbe()){var dashLink=document.querySelector("link[data-dash]");if(dashLink)dashLink.addEventListener("load",dashProbe)}
</script>
<div id="__complete" hidden></div>
</body>
</html>
'''
PAGE_CDN = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Procore open items queue</title>
<script>
(function(){
var TRUNC="This dashboard did not render completely — part of the page was lost on the way to "+
  "the screen, so items may be missing. Do not act on anything below. Ask Claude to show the "+
  "dashboard again.";
var CDN="The dashboard's code could not load from the internet (cdn.jsdelivr.net), so nothing "+
  "below is drawn. Do not act on this page. Ask Claude to show the dashboard again.";
var CODE="The dashboard code failed to finish loading, so nothing below is drawn. Do not act on "+
  "this page. Ask Claude to show the dashboard once more. If this banner shows again, tell "+
  "Claude that the dashboard code did not finish loading.";
var shown=[],settled=0,failed=0,armed=0,decided=0,timer=0,okv,kind="";
function want(){
  var n=document.querySelectorAll("[data-dash]").length;
  return n+(document.getElementById("dash-loader")&&!document.querySelector("script[data-dash]")?1:0);
}
function hide(on){var w=document.querySelector(".wrap");if(w)w.style.display=on?"none":""}
function say(m,gone){
  var w=document.createElement("div");
  w.style.cssText="position:sticky;top:0;z-index:999;background:#a32d2d;color:#fff;padding:12px 16px;"+
    "font:500 14px/1.45 -apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif";
  w.textContent=m;
  document.body.insertBefore(w,document.body.firstChild);
  shown.push(w);
  kind=m;
  if(gone)hide(1);
}
function allIn(){var n=want();return n>0&&settled>=n&&!failed}
function sync(){
  var whole=!!document.getElementById("__complete"),ok=whole&&!!window.__dashOK;
  if(decided){
    if(ok&&shown.length){while(shown.length)document.body.removeChild(shown.pop());hide(0)}
    else if(!ok&&whole&&kind===CDN&&allIn()){shown[0].textContent=kind=CODE}
    return;
  }
  decided=1;
  clearTimeout(timer);
  if(!whole)say(TRUNC,0);
  else if(!ok)say(want()&&!allIn()?CDN:CODE,1);
}
function start(){
  var n=want();
  armed=1;
  if(!document.getElementById("__complete")||failed||allIn())setTimeout(sync,0);
  else timer=setTimeout(sync,n?8000:1500);
}
window.__dashSettle=function(bad){
  settled++;
  if(bad)failed=1;
  if(armed&&(bad||settled>=want()))setTimeout(sync,0);
};
try{Object.defineProperty(window,"__dashOK",{configurable:true,
  get:function(){return okv},set:function(v){okv=v;if(decided)sync()}})}catch(e){}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start);else start();
})();
</script>
<link rel="stylesheet" data-dash="css" href="https://cdn.jsdelivr.net/gh/ssemwal-cdc/claude-sharables@723856faecac1e1ce9bff3ba94da7f1082f8284d/plugins/procore-open-items-review/skills/procore-open-items-review/assets/dashboard.css" integrity="sha384-+t6MQCet/tjm/AWyWU8oBMTnaVkIGKBII014/avUxSXO/S1Lx+l2i+J1Qf6TpvVL" crossorigin="anonymous" onload="__dashSettle()" onerror="__dashSettle(1)">
</head>
<body>
<div class="wrap">
<h2 class="sr">Procore open items dashboard. Every item awaiting Shivam's workflow response is listed with the verdict from the last review. Items he cannot respond to are filtered out. The page is a read-only review; it carries no response controls.</h2>

<div class="top">
  <div>
    <h1>Procore open items</h1>
    <p class="sub" id="sub">…</p>
  </div>
  <div class="topright">
    <span class="pill" id="conn" style="background:var(--warn-bg);color:var(--warn-fg)">Snapshot</span>
    <button class="primary" onclick="sendRun()">Re-check Procore now ↗</button>
  </div>
</div>
<p class="fresh" id="freshtext"></p>

<div class="cards" id="cards"></div>

<div class="toolbar">
  <span class="fgrp"><span class="tbl">Sort</span>
    <select id="fSort" onchange="setView('sort',this.value)">
      <option value="newest">Newest first — latest deadline</option>
      <option value="oldest">Oldest first — most overdue</option>
      <option value="amtDesc">$ descending</option>
      <option value="amtAsc">$ ascending</option>
      <option value="doc">Item #</option>
    </select></span>
  <span class="fgrp"><span class="tbl">Campus</span>
    <select id="fCampus" onchange="setView('campus',this.value)"></select></span>
  <span class="fgrp"><span class="tbl">Building</span>
    <select id="fBldg" onchange="setView('bldg',this.value)"></select></span>
  <span class="fgrp"><span class="tbl">Type</span>
    <select id="fType" onchange="setView('type',this.value)"></select></span>
  <input class="search" id="fQ" type="text" placeholder="Search title, vendor, id…" oninput="setView('q',this.value)">
  <span class="chip" id="fReset" onclick="resetView()">Reset</span>
</div>

<div id="bandsen" aria-hidden="true"></div>
<div id="floathdr" aria-hidden="true"></div>

<div id="rows"></div>
<div id="tiedwrap"></div>
<div id="vtiedwrap"></div>
<div id="ungatedwrap"></div>
<div id="skipwrap"></div>

<div class="freshbox" style="margin-top:24px">
  <div class="freshtext">Verdicts are written by the procore-open-items-review skill. Procore has no MCP connector, so this page cannot re-query the queue by itself — a re-check runs the review again through the browser and republishes this page.</div>
  <button class="primary" onclick="sendRun()">Re-check Procore now ↗</button>
</div>
</div>

<script>
var REVIEW=/*__REVIEW_DATA__*/{"lastRun":"","lastRunISO":"","suppressed":0,"config":{},"items":[]}/*__END__*/;
</script>
<script id="dash-loader">
(function(){var s=document.createElement("script");
s.src="https://cdn.jsdelivr.net/gh/ssemwal-cdc/claude-sharables@723856faecac1e1ce9bff3ba94da7f1082f8284d/plugins/procore-open-items-review/skills/procore-open-items-review/assets/dashboard.js";
s.integrity="sha384-7o9Sj58xa8vftIfzazpeZqX6ypYVvYr0t4oGCH6OaLKKp2jObYmw/JLq3aFdn/Dd";
s.crossOrigin="anonymous";
s.setAttribute("data-dash","js");
s.onload=function(){window.__dashSettle()};
s.onerror=function(){window.__dashSettle(1)};
document.head.appendChild(s)})();
</script>
<div id="__complete" hidden></div>
</body>
</html>
'''
#__END_BUILT:page__

def demote_verdict(verdict, kind, wf_id, wf_type, tool_id):
    """The verdict as published. A row that cannot be gated, or whose cost fields were never
    mapped, fails closed whatever the run wrote. Applied to the last review's verdict too."""
    if kind == "cco" and not wf_id:
        return "ungated"
    if kind == "com" and not wf_type:
        return "ungated"
    if kind == "icr" and not tool_id and verdict in ("clear", "tied", "vendor-tied"):
        return "skipped"
    if verdict == "vendor-tied" and kind != "icr":
        return "skipped"
    return verdict


def main():
    log = json.load(open(LOG, encoding="utf-8"))
    # The page is built into this file, comments already stripped. A normal run takes the
    # default page, with its code inline. --cdn takes the page with the pinned tags.
    tpl = PAGE_CDN if CDN else PAGE_DEFAULT

    if tpl.count(S) != 1 or tpl.count(E) != 1:
        sys.exit("ABORT: the page built into this script lacks its data block "
                 "sentinels. Do not regenerate the page. Copy publish_dashboard.py from the plugin again and retry.")

    cfg = log.get("config") or {}
    if not cfg.get("company"):
        sys.exit("ABORT: config.company missing from %s (your Procore company id). "
                 "Run the first-time setup before publishing." % os.path.basename(LOG))

    # A GenericToolItem belongs to a custom tool, and one queue can carry several of them -
    # observed 2026-09-01: Internal Change Risk and Customer Change Risk, the
    # second one 37 of 62 items and unknown to the config. config.customTools maps the queue's
    # item_subtype to that tool's id and its own cost-field mapping, because both differ per
    # tool. config.icrToolId is the floor for a config written before customTools existed,
    # where one tool really was all there was.
    tools = cfg.get("customTools") or {}
    floor = str(cfg.get("icrToolId", "") or "")
    if not tools and not floor:
        sys.exit("ABORT: neither config.customTools nor config.icrToolId is set in %s, so no "
                 "custom tool id is known and no change-risk record can be linked. Run the "
                 "first-time setup before publishing." % os.path.basename(LOG))

    items, bad, ungated, untyped, unmapped = [], [], [], [], []
    # No prior run in the log is a first run: there is nothing to compare, so no row gets a label.
    prior_day = hist_day(log.get("priorRunTime"))
    for key, it in (log.get("items") or {}).items():
        kind = it.get("kind", "icr")
        verdict = it.get("verdict", "skipped")
        if verdict not in VERDICTS:
            bad.append("%s has verdict %r" % (key, verdict))
        campus, bldg = split_project(it.get("project", ""))
        amt = it.get("amount", None)
        # A CCO can only be gated through its commitment change order id. Without one there is no
        # query that works, and guessing the package id is worse than not offering the buttons:
        # workflows/instances 400s on it, so the gate can never be confirmed for that item.
        wf_id = str(it.get("wfId", "") or "")
        # Same shape one type along. A commitment's kind cannot say whether the workflow wants
        # PurchaseOrderContract or WorkOrderContract, and guessing is not safe: both are valid
        # workflowable types, so the wrong one with the right id returns 200 with zero rows rather
        # than a 400 - and Step 8 reads an empty instance as "already actioned elsewhere, skip it".
        # A live contract would be logged as done without a click. Fail closed instead.
        wf_type = str(it.get("wfType", "") or "")
        # Which custom tool this item lives in decides its record link, and - through the cost
        # field mapping - which figures the ICR checks were able to read at all. Guessing is the
        # silent failure: a link built with the wrong tool id resolves to a page in the wrong
        # tool, and cost fields read from the wrong mapping are simply absent, which reads as a
        # blank field rather than as a check that never ran. So fail closed on both counts - no
        # link rather than a wrong one, and an item whose cost fields were never located cannot
        # be `clear`. The row is still reviewed and still shown: the workflow gate is per item
        # and independent of this. Only the reading is incomplete.
        subtype = str(it.get("subtype", "") or "")
        tool_id = ""
        cause = str(it.get("skipCause", "") or "")
        if kind == "icr":
            tool_id = (str((tools.get(subtype) or {}).get("toolId", "") or "") if tools
                       else floor)
        raw = verdict
        verdict = demote_verdict(raw, kind, wf_id, wf_type, tool_id)
        if verdict == "ungated" and raw not in ("skipped", "ungated"):
            (ungated if kind == "cco" else untyped).append(key)
        if kind == "icr" and not tool_id:
            unmapped.append("%s (%s)" % (key, subtype or "no subtype recorded"))
            if verdict == "skipped" and raw != "skipped":
                # This demotion is itself the cause, so the group names it with no help from the log.
                cause = cause or "not-mapped"
        row = {
            "key": key,
            "id": str(it.get("itemId", "")),
            "pid": str(it.get("projectId", "")),
            "cid": str(it.get("commitmentId", "") or ""),
            "kind": kind,
            "subtype": subtype,
            "toolId": tool_id,
            "wf": wf_type or WF.get(kind, "GenericToolItem"),
            "wfId": wf_id or str(it.get("itemId", "")),
            "type": it.get("type", kind.upper()),
            "doc": it.get("docNo", ""),
            "vendor": it.get("counterparty", ""),
            "campus": campus,
            "bldg": bldg,
            "projLabel": ("%s · %s" % (campus, bldg)).strip(" ·"),
            "amt": (abs(float(amt)) if amt not in (None, "") else None),
            "due": it.get("dueDate") or None,
            "step": it.get("step", ""),
            "resp": it.get("responses", []) if verdict != "ungated" else [],
            "verdict": verdict,
            "head": it.get("head", ""),
            "facts": it.get("facts", []),
            "po": it.get("context", ""),
            "poWarn": it.get("warning", ""),
            "detail": it.get("detail", ""),
            # The one field that evidences the verdict rather than asserting it. A list
            # here rather than NetSuite's single name: one Procore item can carry several
            # PCIs, each with its own attachment. On a clear, tied or vendor-tied whole-entry carry,
            # this is the verdict-setting run's own supportRead, not necessarily this
            # run's - SKILL.md's "On each run" section is the source of truth for that.
            "att": ", ".join(it.get("supportRead") or []),
            # supportCarried is the skipped shortcut's own bookkeeping: files read on an
            # earlier run and not reopened this one. Kept apart from "att" so a carried
            # file never reads as this run's own work, on a skipped item or anywhere else.
            "carried": ", ".join(it.get("supportCarried") or []),
        }
        # The log keeps the verdict before demotion, so the last review's verdict goes through the
        # same demotion: a row demoted every run must not read "Changed" every run.
        prev = str(it.get("prevVerdict") or "")
        if prev:
            prev = demote_verdict(prev, kind, wf_id, wf_type, tool_id)
        h = hist_for(it, verdict, prior_day, HIST_LABELS, HIST_WAITING, prev) if prior_day else None
        if h:
            row["hist"] = h
        # A missing cause is kept as no key: the page puts the row in Other, never drops it.
        if verdict == "skipped" and cause:
            row["cause"] = cause
        items.append(row)

    if bad:
        sys.exit("ABORT: unknown verdict(s) - " + "; ".join(bad) +
                 ". Allowed: " + ", ".join(VERDICTS))

    if ungated:
        print("WARNING: no wfId, so demoted to ungated - the gate could not be read: " +
              ", ".join(ungated) + ". Resolve each one's commitment change order id "
              "from line_items[].holder.id on the package payload (Step 2) and "
              "re-publish to show each one under its own step and due date.")

    if unmapped:
        print("WARNING: no custom tool mapped for: " + ", ".join(unmapped) +
              ". These rows render without an Open in Procore link, and any that were clear "
              "are demoted to skipped, because the cost fields the ICR checks read are mapped "
              "per tool and none was found for this subtype. Add the subtype to "
              "config.customTools with its toolId and costFields (Step 1) and re-publish. Do "
              "not point them at another tool's id - the link resolves to a real page in the "
              "wrong tool, which is indistinguishable from the right one.")

    if untyped:
        print("WARNING: no wfType on a commitment, so demoted to ungated - the gate could "
              "not be read: " + ", ".join(untyped) + ". Record the queue's item_type verbatim "
              "- PurchaseOrderContract or WorkOrderContract (Step 2) - and re-publish to show "
              "each one's own step. It decides the record link's collection, and the wrong "
              "one returns an empty instance rather than an error.")

    # An item with a blank commitmentId on a kind whose link needs it renders no link at all.
    nocid = [i["key"] for i in items if i["kind"] in ("inv", "cco") and not i["cid"]]
    if nocid:
        print("WARNING: blank commitmentId, so no Open in Procore link: " + ", ".join(nocid) +
              ". Set commitmentId (Step 7): the requisition's commitment_id on an inv, the "
              "package's contract_id on a cco.", file=sys.stderr)

    # A skipped item is compact by design (below), so it is never thin.
    thin = [i["doc"] for i in items
            if i["verdict"] != "skipped" and (not i["head"] or not i["facts"])]
    if thin:
        print("WARNING: no head/facts for: " + ", ".join(thin) +
              " - these rows will render thin", file=sys.stderr)

# retired: see branch archive/actionable-retired, actionable-retired/procore-open-items-review/publish_dashboard.cut.py, review-only-mode

    cap_details(items)

    # A skipped row is one line and a head: no facts, detail, context or verbs. Cuts the bytes
    # the render pays for rows nobody acts on.
    items = [trim_unread({k: i[k] for k in SKIPPED_KEYS if k in i}
                         if i["verdict"] == "skipped" else i)
             for i in items]

    payload = {
        "lastRun": log.get("lastRunTime") or log.get("lastCompletedRun", ""),
        "lastRunISO": log.get("lastRunISO", "") or (
            (log.get("lastRunTime") or "").replace(" ", "T")),
        "suppressed": log.get("suppressed", 0),
        # icrToolId stays as the template's floor for items with no toolId of their own -
        # a render from a log written before subtypes were recorded. Per-item toolId wins.
        "config": {"company": str(cfg["company"]), "icrToolId": floor},
        "items": items,
    }
    if not prior_day:
        payload["firstRun"] = True

    a = tpl.index(S) + len(S)
    b = tpl.index(E)
    blob = serialise(payload)
    out = tpl[:a] + blob + tpl[b:]

    # the injected block must be the only difference
    assert len(out) - len(tpl) == len(blob) - (b - a)

    open(OUT, "w", encoding="utf-8").write(out)
    hist_stamp(log, LOG)

    #__SHARED:pub-render-archive__
    # Keep a short rolling archive of what was actually rendered. Two uses: diff a bad render
    # against the last good one to see what changed, and re-render from disk without re-running
    # the whole review, which costs a fresh queue read and re-reading every attachment.
    #
    # Seven weekday slots, overwritten in place, rather than dated files. The workspace folder is
    # usually cloud-synced, where creating and overwriting work but deleting is typically blocked,
    # so anything that accumulates can never be cleaned up. Best-effort: never fail a publish.
    try:
        arc = os.path.join(HERE, "renders")
        os.makedirs(arc, exist_ok=True)
        slot = datetime.date.today().strftime("%a").lower()
        with open(os.path.join(arc, slot + ".html"), "w", encoding="utf-8") as fh:
            fh.write(out)
    except OSError as exc:
        print("note: render archive not written (%s)" % exc, file=sys.stderr)
    #__END_SHARED:pub-render-archive__

    n = len(items)
    flagged = sum(1 for i in items if i["verdict"] == "flagged")
    tied = sum(1 for i in items if i["verdict"] == "tied")
    vtied = sum(1 for i in items if i["verdict"] == "vendor-tied")
    skipped = sum(1 for i in items if i["verdict"] == "skipped")
    ungated = sum(1 for i in items if i["verdict"] == "ungated")
    print("wrote %s" % OUT)
    print("%d items (%d flagged, %d tied, %d vendor tied, %d skipped, %d ungated) as of %s"
          % (n, flagged, tied, vtied, skipped, ungated, payload["lastRun"]))
    print("headline: %d awaiting you · %d flagged · %d tie out · %d vendor tied · %d skipped · dashboard updated"
          % (n, flagged, tied, vtied, skipped))
    print("suppressed (cannot respond): %s" % payload["suppressed"])


if __name__ == "__main__":
    main()
