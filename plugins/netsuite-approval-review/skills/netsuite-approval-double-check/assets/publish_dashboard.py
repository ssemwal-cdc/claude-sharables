#!/usr/bin/env python3
"""Publish the NetSuite approval queue dashboard.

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
LOG = os.path.join(HERE, "_netsuite_review_log.json")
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
TEMPLATE_VERSION = "v25"


# The only three verdicts this review produces (Step 6 of SKILL.md). An unknown value used to
# fall straight through the template's pill logic into "Clear" - a fail-open on the one field
# that decides what gets approved - so it aborts the publish instead. Procore's script has
# had this guard since it shipped; this side never got it.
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

VERDICTS = ("clear", "history-open", "flagged")
# The words and the verdicts the shared history rule (below) reads. A verdict waits when a person
# is holding it up, so the two that need a follow-up carry `since` and clear does not.
HIST_LABELS = {"clear": "Clear", "flagged": "Flagged", "history-open": "History open"}
HIST_WAITING = ("flagged", "history-open")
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


#__BUILT:page__
# Generated by scripts/build_page.py from dashboard_template.html, dashboard.css and dashboard.js.
# Edit those three files, then run `python3 scripts/shared_blocks.py --sync`. Never edit this section.
PAGE_DEFAULT = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>NetSuite approval queue</title>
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
.row.vhist{border-left-color:var(--warn-fg)}
.row.vflag{border-left-color:var(--bad-fg)}
.rh{display:flex;align-items:baseline;gap:9px;flex-wrap:wrap}
.doc{font-size:15px;font-weight:600;flex:1;min-width:130px}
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
.po.unlinked{border-left-color:var(--warn-line);background:var(--warn-bg)}
.po.failed{border-left:2px dashed var(--ctl2);background:transparent;box-shadow:inset 0 0 0 1px var(--line)}
.polink{font-weight:650;letter-spacing:.07em;text-transform:uppercase}
.det{font-size:13px;color:var(--ink2);line-height:1.7;margin:10px 0 0;display:none}
.acts{display:flex;gap:8px;align-items:center;margin-top:11px;padding-top:10px;border-top:1px solid var(--line);flex-wrap:wrap}
.acts a{font-size:12.5px;color:var(--ink2);text-decoration:none}
.acts a:hover{color:var(--ink);text-decoration:underline}
button{font-weight:500;font-size:12.5px;line-height:1.2;font-family:inherit;padding:7px 13px;background:transparent;border:1px solid var(--ctl);border-radius:var(--r);color:var(--ink);cursor:pointer;transition:background .15s ease,border-color .15s ease,color .15s ease}
button:hover{background:var(--sunk);border-color:var(--ctl2)}
button:focus-visible{outline:2px solid var(--acc-fg);outline-offset:2px}
input[type=text]{width:100%;font-weight:400;font-size:13px;font-family:inherit;padding:8px 11px;border:1px solid var(--ctl);border-radius:var(--r);margin-top:10px;background:var(--card);color:var(--ink)}
input[type=text]:focus{border-color:var(--acc-fg);outline:2px solid var(--acc-bg)}
a{color:var(--acc-fg);text-decoration:none;font-size:12.5px}
a:hover{text-decoration:underline}
.topright{display:flex;align-items:center;gap:10px;flex-wrap:wrap;justify-content:flex-end}
.note{font-size:12.5px;color:var(--ink3);margin:6px 0 0}
.banner{border-radius:var(--r2);padding:12px 15px;margin-bottom:14px;font-size:13.5px}
.empty{text-align:center;padding:42px 20px;color:var(--ink2);font-size:14px;background:var(--card);border:1px dashed var(--ctl);border-radius:var(--r2)}
h2{font-size:15px;font-weight:600;margin:22px 0 0}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.toolbar{display:flex;gap:8px 10px;align-items:center;flex-wrap:wrap;background:var(--card);border:1px solid var(--line);border-radius:var(--r2);padding:11px 13px;margin:16px 0 0;box-shadow:var(--sh1)}
.fgrp{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;flex:0 0 auto;min-width:0;max-width:100%}
.fgrp select{min-width:0;text-overflow:ellipsis}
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
<h2 class="sr">NetSuite approval queue dashboard. Each item pending your approval is listed with its verdict from the last review, its aging, and the funding purchase order context. The page is a read-only review; it carries no decision controls.</h2>

<div class="top">
  <div>
    <h1>Approval queue</h1>
    <p class="sub" id="sub">…</p>
  </div>
  <div class="topright">
    <span class="pill" id="conn" style="background:var(--warn-bg);color:var(--warn-fg)">Snapshot</span>
    <button class="primary" onclick="sendRun()">Re-run the check now ↗</button>
  </div>
</div>
<p class="fresh" id="freshtext"></p>

<div class="cards" id="cards"></div>

<div class="toolbar">
  <span class="fgrp"><span class="tbl">Sort</span>
    <select id="fSort" onchange="setView('sort',this.value)">
      <option value="newest">Newest first</option>
      <option value="oldest">Oldest first</option>
      <option value="verdict">Verdict — flagged first</option>
      <option value="amtDesc">$ descending</option>
      <option value="amtAsc">$ ascending</option>
      <option value="vendor">Vendor A–Z</option>
    </select></span>
  <span class="fgrp"><span class="tbl">Type</span>
    <select id="fType" onchange="setView('type',this.value)"></select></span>
  <span class="fgrp"><span class="tbl">Vendor</span>
    <select id="fVendor" onchange="setView('vendor',this.value)"></select></span>
  <input class="search" id="fQ" type="text" placeholder="Search document, vendor, id…" oninput="setView('q',this.value)">
  <span class="chip" id="fReset" onclick="resetView()">Reset</span>
</div>

<div id="bandsen" aria-hidden="true"></div>
<div id="floathdr" aria-hidden="true"></div>

<div id="banners"></div>

<div id="rows"></div>

<p class="note" style="margin-top:22px">Verdicts are written by the netsuite-approval-double-check skill. This page is a snapshot and never queries NetSuite by itself. A verdict is a recommendation; every approval is still made in NetSuite by you.</p>
</div>

<script>
var REVIEW=/*__REVIEW_DATA__*/{"lastRun":"","items":[]}/*__END__*/;
</script>
<script>
var ACCT="";
ACCT=(REVIEW.config&&REVIEW.config.account)||"";


var VKEY="ns_view_v2", OLDVKEY="ns_view_v1";
var DEFV={sort:"newest",type:"all",vendor:"all",q:""};
var view=Object.assign({},DEFV);
try{
  var sv=JSON.parse(localStorage.getItem(VKEY)||"null");
  if(!sv){var old=JSON.parse(localStorage.getItem(OLDVKEY)||"null");
          if(old){sv=Object.assign({},old); delete sv.sort}}
  if(sv)view=Object.assign(view,sv);
}catch(e){}
function saveView(){try{localStorage.setItem(VKEY,JSON.stringify(view))}catch(e){}}
function setView(k,v){
  view[k]=v; saveView(); render();
  if(k==="q"){var e=document.getElementById("fQ"); if(e){e.focus(); e.setSelectionRange(e.value.length,e.value.length)}}
}
function resetView(){view=Object.assign({},DEFV);saveView();render()}
function viewActive(){return view.type!=="all"||view.vendor!=="all"||!!view.q}

function applyView(list){
  var q=(view.q||"").toLowerCase().trim();
  var out=list.filter(function(r){
    var i=r.it;
    if(view.type!=="all"   && i.type!==view.type)return false;
    if(view.vendor!=="all" && i.vendor!==view.vendor)return false;
    if(q){
      var hay=(i.doc+" "+i.vendor+" "+i.type+" "+(i.id||"")+" "+i.head).toLowerCase();
      if(hay.indexOf(q)<0)return false;
    }
    return true;
  });
  var s=view.sort;
  out.sort(function(a,b){
    var ai=a.it, bi=b.it;
    var ad=ageDaysRaw(ai.trandate), bd=ageDaysRaw(bi.trandate);
    function bydate(oldestFirst){
      if(ad==null&&bd==null)return 0;
      if(ad==null)return 1;
      if(bd==null)return -1;
      return oldestFirst?bd-ad:ad-bd;
    }
    switch(s){
      case "oldest":  return bydate(true) || (ai.id||0)-(bi.id||0);
      case "amtDesc": return (bi.amt||0)-(ai.amt||0);
      case "amtAsc":  return (ai.amt||0)-(bi.amt||0);
      case "vendor":  return String(ai.vendor).localeCompare(String(bi.vendor),undefined,{numeric:true}) ||
                             (bi.amt||0)-(ai.amt||0);
      case "verdict": var o={flagged:0,"history-open":1,clear:2};
                      return (o[a.c.state]-o[b.c.state]) || (bi.amt||0)-(ai.amt||0);
      default:        return bydate(false) || (bi.id||0)-(ai.id||0);
    }
  });
  return out;
}

function fillFilters(rows){
  function counts(arr,key){var o={};arr.forEach(function(r){var v=r.it[key];o[v]=(o[v]||0)+1});return o}
  function opts(vals,cts,cur){
    return '<option value="all">All</option>'+vals.map(function(v){
      return '<option value="'+esc(v)+'"'+(v===cur?' selected':'')+'>'+esc(v)+' ('+cts[v]+')</option>'}).join("");
  }
  var types=[]; rows.forEach(function(r){if(types.indexOf(r.it.type)<0)types.push(r.it.type)}); types.sort();
  var tSel=document.getElementById("fType");
  tSel.innerHTML=opts(types,counts(rows,"type"),view.type);
  if(types.indexOf(view.type)<0 && view.type!=="all"){view.type="all";tSel.value="all"}

  var scope = view.type==="all" ? rows : rows.filter(function(r){return r.it.type===view.type});
  var vends=[]; scope.forEach(function(r){if(vends.indexOf(r.it.vendor)<0)vends.push(r.it.vendor)});
  vends.sort(function(a,b){return String(a).localeCompare(String(b),undefined,{numeric:true})});
  var vSel=document.getElementById("fVendor");
  vSel.innerHTML=opts(vends,counts(scope,"vendor"),view.vendor);
  if(vends.indexOf(view.vendor)<0 && view.vendor!=="all"){view.vendor="all";vSel.value="all"}
  vSel.title=vSel.options[vSel.selectedIndex]?vSel.options[vSel.selectedIndex].text:"";

  document.getElementById("fSort").value=view.sort;
  var qEl=document.getElementById("fQ"); if(qEl.value!==view.q)qEl.value=view.q;
  tSel.className=view.type!=="all"?"act":"";
  vSel.className=view.vendor!=="all"?"act":"";
  document.getElementById("fReset").className="chip"+(viewActive()||view.sort!==DEFV.sort?" on":"");
}

var money=function(n){return Math.abs(n).toLocaleString("en-US",{style:"currency",currency:"USD",minimumFractionDigits:2})};
function compactMoney(n){
  n=Math.abs(n||0);
  if(n<1000)return "$"+Math.round(n);
  var k=Math.round(n/1000);
  if(k>=1000)return "$"+(Math.round(n/1e5)/10)+"m";
  return "$"+k.toLocaleString()+"k";
}
function parseNsDate(s){if(!s)return null;var p=String(s).split("/");if(p.length!==3)return null;return new Date(+p[2],+p[0]-1,+p[1])}
function ageDaysRaw(s){var d=parseNsDate(s);if(!d)return null;return Math.floor((Date.now()-d.getTime())/86400000)}
function ageDays(s){var a=ageDaysRaw(s);return a==null?null:Math.max(0,a)}
function esc(s){return String(s==null?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")}
function nav(a){
  if(window.openLink){try{window.openLink(a.href);return false}catch(e){}}
  return true
}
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
function recUrl(id){return "https://"+ACCT+".app.netsuite.com/app/accounting/transactions/transaction.nl?id="+id}


function ageOfRun(){var t=new Date(REVIEW.lastRunISO).getTime();if(isNaN(t))return null;return Math.max(0,Math.round((Date.now()-t)/60000))}
function ageText(){var m=ageOfRun();if(m==null)return "";
  if(m<2)return "just now"; if(m<60)return m+" minutes ago";
  var h=Math.round(m/60); if(h<24)return h+" hour"+(h>1?"s":"")+" ago";
  var d=Math.round(h/24); return d+" day"+(d>1?"s":"")+" ago";}

function classify(it){return{state:it.verdict,stale:true}}

var STALE_NOTE=" — this snapshot is getting old. NetSuite may have moved on; re-run before acting on anything below.";
function freshTick(){
  var stale=isStale();
  var ft=document.getElementById("freshtext");
  ft.className="fresh"+(stale?" stale":"");
  ft.innerHTML='Reviewed '+ageText()+' · '+esc(REVIEW.lastRun)+(window.__histTail?' · '+esc(window.__histTail):'')+(stale?STALE_NOTE:'');
  var conn=document.getElementById("conn");
  conn.textContent=stale?"Snapshot · "+ageText():"Snapshot · fresh";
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
  var rows=REVIEW.items.map(function(it){return{it:it,c:classify(it)}});

  var pending=rows.length;
  var clear=rows.filter(function(r){return r.c.state==="clear"}).length;
  var hist=rows.filter(function(r){return r.c.state==="history-open"}).length;
  var flagged=rows.filter(function(r){return r.c.state==="flagged"}).length;
  var total=rows.reduce(function(s,r){return s+r.it.amt},0);
  var ages=rows.map(function(r){return ageDays(r.it.trandate)}).filter(function(a){return a!=null});
  var oldest=ages.length?Math.max.apply(null,ages):0;

  document.getElementById("sub").textContent=pending+" pending your approval";
  freshTick();

  var b="";
  document.getElementById("banners").innerHTML=b;

  fillFilters(rows);
  var vrows=applyView(rows), hidden=rows.length-vrows.length;
  window.__histTail=histTail(vrows.map(function(r){return r.it}));
  freshTick();

  var vClear=vrows.filter(function(r){return r.c.state==="clear"}).length;
  var vHist=vrows.filter(function(r){return r.c.state==="history-open"}).length;
  var vFlagged=vrows.filter(function(r){return r.c.state==="flagged"}).length;
  var vTotal=vrows.reduce(function(s,r){return s+r.it.amt},0);
  var vAges=vrows.map(function(r){return ageDays(r.it.trandate)}).filter(function(a){return a!=null});
  var vOldest=vAges.length?Math.max.apply(null,vAges):0;

  window.__vsum=(hidden>0?vrows.length+" of "+rows.length+" shown":rows.length+" pending")+
                (vFlagged?" · "+vFlagged+" flagged":"")+(vHist?" · "+vHist+" history open":"");

  document.getElementById("cards").innerHTML=
   cd("Clear",ofTotal(vClear,clear),"var(--ok-fg)")+
   cd("History open",ofTotal(vHist,hist),"var(--warn-fg)")+
   cd("Flagged",ofTotal(vFlagged,flagged),"var(--bad-fg)")+
   cd("Oldest",ofTotal(vOldest?vOldest+"d":"–",oldest?oldest+"d":"–"))+
   cd("In queue",ofTotal(total?compactMoney(vTotal):"$0",total?compactMoney(total):"$0"));

  var body="";
  vrows.forEach(function(r){body+=itemRow(r.it,r.c)});
  document.getElementById("rows").innerHTML=
   (hidden>0?'<p class="hid">'+hidden+' item'+(hidden>1?'s':'')+' hidden by the current filter. <a href="#" onclick="resetView();return false">Show everything</a></p>':"")+
   (body||'<div class="empty">'+(viewActive()?"No items match this filter.":"Nothing pending your approval right now.")+'</div>');

  floatPaint();
  trimMores();
}
function ofTotal(v,t){return String(v)===String(t)?String(t)
  :v+'<span class="of"> of '+t+'</span>'}
function cd(l,v,col){return '<div class="card"><div class="l">'+l+'</div><div class="v"'+(col?' style="color:'+col+'"':'')+'>'+v+'</div></div>'}

function poLine(it){
  if(!it.poRef&&!it.poLink)return "";
  var st=it.poLink||"", lab, col="";
  if(st==="linked")        lab="Applied to "+esc(it.poRef);
  else if(st==="unlinked"){lab="No PO applied in NetSuite"+(it.poRef?" \u00b7 record names "+esc(it.poRef):"");col="var(--warn-fg)"}
  else if(st==="failed")  {lab="PO linkage could not be read \u00b7 not checked";col="var(--warn-fg)"}
  else                     lab=esc(it.poRef);
  return '<span class="polink"'+(col?' style="color:'+col+'"':'')+'>'+lab+'</span><br>';
}

function itemRow(it,c2){
  var k=it.key!=null?it.key:it.id;
  var cls="row";
  var a=ageDays(it.trandate);
  var st=c2.state, vc, vt, vk;
  if(st==="flagged"){vc="var(--bad-fg)";vt="Flagged";vk=" vflag"}
  else if(st==="history-open"){vc="var(--warn-fg)";vt="History open";vk=" vhist"}
  else if(st==="clear"){vc="var(--ok-fg)";vt="Clear";vk=" vclear"}
  else{vc="var(--bad-fg)";vt="Unknown";vk=" vflag"}
  var sn=it.hist?histSince(it,vc):"", cl=it.hist?histChange(it,!!sn):"";
  var vlab='<span class="vlab" style="color:'+vc+'">'+vt+'</span>'+sn+' · '+(cl?cl+' · ':'');
  var h='<div class="'+cls+vk+'" id="row'+k+'">'+
  '<div class="rh">'+
  '<span class="doc">'+esc(it.type)+' · '+esc(it.doc)+'</span>'+
  '<span class="amt">'+money(it.amt)+'</span></div>'+
  '<p class="ven">'+vlab+esc(it.vendor)+(a!=null?' <span style="color:'+(a>14?"var(--bad-fg)":"var(--ink3)")+'">· '+a+' days pending'+(a>14?' · over 14d':'')+'</span>':'')+'</p>';
  h+='<p class="head">'+esc(it.head)+'</p>'+
  '<ul class="f">'+it.facts.map(function(f){return '<li>'+esc(f)+'</li>'}).join("")+'</ul>'+
  '<div class="po'+(it.poLink==="unlinked"?" unlinked":it.poLink==="failed"?" failed":"")+'">'+poLine(it)+esc(it.po)+
  (it.poWarn?'<div class="pwarn"><span class="lbl">Worth clearing separately</span>'+
   (c2.state==="history-open"
     ?'<span class="full" id="pw'+k+'">'+esc(it.poWarn)+'</span></div>'
     :'<span class="txt" id="pw'+k+'">'+esc(it.poWarn)+'</span>'+
      '<button class="more" onclick="pwtog('+k+',this)">more</button></div>'):'')+'</div>'+
  '<p class="det" id="det'+k+'">'+esc(it.detail)+
   (it.dcut?' <a href="#" onclick="fullDetail('+k+');return false">Full detail ↗</a>':'')+
   (it.att?'<br><span class="att">Read: '+esc(it.att)+'</span>':'')+'</p>'+
  '<div class="acts">'+
  '<span style="flex:1"></span>'+
  '<a href="#" onclick="tog('+k+',this);return false">Show detail</a>'+
  (it.id?'<a href="'+recUrl(it.id)+'" target="_blank" rel="noopener" onclick="return nav(this)">Open record</a>':'')+
  '</div>';
  return h+'</div>'
}

function pwtog(id,btn){var t=document.getElementById("pw"+id);if(!t)return;
  var open=t.className.indexOf("open")>=0;
  t.className=open?"txt":"txt open";btn.textContent=open?"more":"less"}
function tog(id,btn){var d=document.getElementById("det"+id);var open=d.style.display==="block";d.style.display=open?"none":"block";btn.textContent=open?"Show detail":"Hide detail"}
function fullDetail(k){var it=null;
  for(var i=0;i<REVIEW.items.length;i++){var x=REVIEW.items[i];if((x.key!=null?x.key:x.id)==k){it=x;break}}
  if(it)say("Show me the full detail text for NetSuite "+it.type+" "+it.doc+" (id "+it.id+") exactly as it is written in the review log. Read-only: quote it and change nothing.")}
function sendRun(){say("Run my NetSuite approval check now")}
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
<title>NetSuite approval queue</title>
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
<link rel="stylesheet" data-dash="css" href="https://cdn.jsdelivr.net/gh/ssemwal-cdc/claude-sharables@cb2e763d555704851b0275c682993f8f6598b54b/plugins/netsuite-approval-review/skills/netsuite-approval-double-check/assets/dashboard.css" integrity="sha384-IWviGNZ4t0J2LRSIU5IBoQAOPd1fIJ2GtmgvdB2mXsV1EuWxyrRL8JMJSFPumZ/l" crossorigin="anonymous" onload="__dashSettle()" onerror="__dashSettle(1)">
</head>
<body>
<div class="wrap">
<h2 class="sr">NetSuite approval queue dashboard. Each item pending your approval is listed with its verdict from the last review, its aging, and the funding purchase order context. The page is a read-only review; it carries no decision controls.</h2>

<div class="top">
  <div>
    <h1>Approval queue</h1>
    <p class="sub" id="sub">…</p>
  </div>
  <div class="topright">
    <span class="pill" id="conn" style="background:var(--warn-bg);color:var(--warn-fg)">Snapshot</span>
    <button class="primary" onclick="sendRun()">Re-run the check now ↗</button>
  </div>
</div>
<p class="fresh" id="freshtext"></p>

<div class="cards" id="cards"></div>

<div class="toolbar">
  <span class="fgrp"><span class="tbl">Sort</span>
    <select id="fSort" onchange="setView('sort',this.value)">
      <option value="newest">Newest first</option>
      <option value="oldest">Oldest first</option>
      <option value="verdict">Verdict — flagged first</option>
      <option value="amtDesc">$ descending</option>
      <option value="amtAsc">$ ascending</option>
      <option value="vendor">Vendor A–Z</option>
    </select></span>
  <span class="fgrp"><span class="tbl">Type</span>
    <select id="fType" onchange="setView('type',this.value)"></select></span>
  <span class="fgrp"><span class="tbl">Vendor</span>
    <select id="fVendor" onchange="setView('vendor',this.value)"></select></span>
  <input class="search" id="fQ" type="text" placeholder="Search document, vendor, id…" oninput="setView('q',this.value)">
  <span class="chip" id="fReset" onclick="resetView()">Reset</span>
</div>

<div id="bandsen" aria-hidden="true"></div>
<div id="floathdr" aria-hidden="true"></div>

<div id="banners"></div>

<div id="rows"></div>

<p class="note" style="margin-top:22px">Verdicts are written by the netsuite-approval-double-check skill. This page is a snapshot and never queries NetSuite by itself. A verdict is a recommendation; every approval is still made in NetSuite by you.</p>
</div>

<script>
var REVIEW=/*__REVIEW_DATA__*/{"lastRun":"","items":[]}/*__END__*/;
</script>
<script id="dash-loader">
(function(){var s=document.createElement("script");
s.src="https://cdn.jsdelivr.net/gh/ssemwal-cdc/claude-sharables@cb2e763d555704851b0275c682993f8f6598b54b/plugins/netsuite-approval-review/skills/netsuite-approval-double-check/assets/dashboard.js";
s.integrity="sha384-op69Emk9tdvwHiNKMxyVeGJU+gTMaQGSbRPpPXJAL6alNPkWLLnGcjID8GR4h9cv";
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


def main():
    log = json.load(open(LOG, encoding="utf-8"))
    # The page is built into this file, comments already stripped. A normal run takes the
    # default page, with its code inline. --cdn takes the page with the pinned tags.
    tpl = PAGE_CDN if CDN else PAGE_DEFAULT

    if tpl.count(S) != 1 or tpl.count(E) != 1:
        sys.exit("ABORT: the page built into this script lacks its data block "
                 "sentinels. Do not regenerate the page. Copy publish_dashboard.py from the plugin again and retry.")

    items, bad = [], []
    # No prior run in the log is a first run: there is nothing to compare, so no row gets a label.
    prior_day = hist_day(log.get("priorRunTime"))
    for tid, it in log.get("items", {}).items():
        # No default. The allowlist below catches a WRONG verdict but a MISSING one used to
        # default to "clear" and sail through it - fail-open on the field that decides what gets
        # approved. Procore's sibling defaults to "skipped", i.e. non-actionable; the equivalent
        # here is to have no default at all and let the allowlist abort.
        verdict = it.get("verdict") or ""
        raw = verdict
        if verdict not in VERDICTS:
            bad.append("%s has verdict %r" % (tid, verdict))
        # Fail closed. history-open is the ask-AP warning plus a verdict. With no warning
        # there is nothing to ask, so the item is flagged and the run is told which one.
        if verdict == "history-open" and not str(it.get("poWarning") or "").strip():
            verdict = "flagged"
            print("WARNING: %s was history-open with no poWarning; published as flagged."
                  % (it.get("docNo") or tid))
        row = {
            # A blank id would crash int(). Keep the row (the verdict stands), warn below.
            "id": int(tid) if tid.strip() else None,
            "type": it.get("type", "Bill"),
            "doc": it.get("docNo", ""),
            "vendor": it.get("vendor", ""),
            "amt": abs(float(it.get("amount", 0) or 0)),
            "trandate": it.get("trandate", ""),
            "verdict": verdict,
            "head": it.get("head", ""),
            "facts": it.get("facts", []),
            "po": it.get("poContext", ""),
            "poWarn": it.get("poWarning", ""),
            # The PO the bill is actually applied to, resolved from the transaction
            # linkage - never from the typed custbody3 reference. poLink says which of
            # linked/unlinked/failed produced it, so the dashboard can never present an
            # unconfirmed PO as confirmed.
            "poRef": it.get("poRef", ""),
            "poLink": it.get("poLink", ""),
            "detail": it.get("detail", ""),
            # The one field that evidences the verdict rather than asserting it. Rendered
            # inside Show detail, so a clear item can be asked what was actually read.
            "att": it.get("attachmentFile", ""),
        }
        # The log keeps the verdict before demotion. When the run's verdict is the one the last
        # review wrote, the last review was demoted the same way, so a row demoted every run must
        # not read "Changed" every run. A different last verdict stays as the log has it: the
        # warning that decided its demotion is gone.
        prev = str(it.get("prevVerdict") or "")
        if prev and prev == raw:
            prev = verdict
        h = hist_for(it, verdict, prior_day, HIST_LABELS, HIST_WAITING, prev) if prior_day else None
        if h:
            row["hist"] = h
        items.append(row)

    if bad:
        sys.exit("ABORT: unknown verdict(s) - " + "; ".join(bad) +
                 ". Allowed: " + ", ".join(VERDICTS))

    order = {"flagged": 0, "history-open": 1, "clear": 2}
    items.sort(key=lambda i: (order.get(i["verdict"], 2), -i["amt"]))

    missing = [i["doc"] for i in items if not i["head"] or not i["facts"]]
    if missing:
        print("WARNING: no head/facts for: " + ", ".join(missing) +
              " - these rows will render thin", file=sys.stderr)

    for n, i in enumerate(i for i in items if i["id"] is None):
        i["key"] = -(n + 1)  # unique DOM key; real ids are positive
    noid = [i["doc"] or "(no docNo)" for i in items if i["id"] is None]
    if noid:
        print("WARNING: blank record id for: " + ", ".join(noid) +
              " - these rows render with no Open record link", file=sys.stderr)

    cfg = log.get("config") or {}
    # `account` builds every record URL, so it is required on both routes. `me` and `tool` are
    # connector-only: Step 0 omits them in browser mode by design, because the bill portlets are
    # per-user saved searches already scoped to whoever is signed in, so there is no id to
    # configure and nothing to confuse with someone else's. Requiring all three unconditionally
    # made the documented no-connector route impossible to finish - the review completed and then
    # aborted, telling the user to redo a first-run setup they had done correctly.
    required = [("account", "the NetSuite account id")]
    if cfg.get("mode") == "connector" or cfg.get("tool"):
        required += [("me", "your NetSuite employee internal id"),
                     ("tool", "the NetSuite connector tool name")]
    for key, hint in required:
        if not cfg.get(key):
            # Name the file that is actually read; the literal used to say _review_log.json,
            # which is only the pre-migration name, so it sent people to a file that is not there.
            sys.exit("ABORT: config.%s missing from %s (%s). "
                     "Run the first-time setup before publishing - never fall back "
                     "to another person's identity." % (key, os.path.basename(LOG), hint))

    cap_details(items)

    payload = {
        "lastRun": log.get("lastRunTime") or log.get("lastCompletedRun", ""),
        "lastRunISO": log.get("lastRunISO", "") or (
            (log.get("lastRunTime") or "").replace(" ", "T")),
        "config": {"me": cfg.get("me", ""), "tool": cfg.get("tool", ""),
                   "account": cfg["account"]},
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
    flagged = sum(1 for i in items if i["verdict"] == "flagged")
    print("wrote %s" % OUT)
    hist = sum(1 for i in items if i["verdict"] == "history-open")
    print("%d items (%d flagged, %d history open) as of %s" % (len(items), flagged, hist, payload["lastRun"]))
    print("headline: %d pending · %d flagged · %d history open · dashboard updated" % (len(items), flagged, hist))
    if cfg.get("tool"):
        print("identity: employee %s via %s" % (cfg["me"], cfg["tool"]))
    else:
        print("identity: browser route, portlet-scoped queue (no connector)")

if __name__ == "__main__":
    main()
