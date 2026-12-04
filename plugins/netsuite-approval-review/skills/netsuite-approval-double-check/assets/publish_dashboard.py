#!/usr/bin/env python3
"""Publish the NetSuite approval queue dashboard.

Reads the review log beside this script, injects it into dashboard_template.html, and writes
index.html, whose contents are then rendered inline with show_widget.

The template holds the entire layout and all behaviour. This script only ever
replaces the data block between the sentinels. Nothing here regenerates HTML,
so the dashboard cannot drift between runs.

The layout is split in three: dashboard_template.html is the shell (markup, data block, guard),
and dashboard.css and dashboard.js are the code. Both files are inlined by default, because the chat widget never
runs a <script src> written in the page. --inline says the same and changes nothing. --cdn is
the opt-in: a pinned tag stays a CDN tag. It is off by default and not for a normal run. The
flag is never stored.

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
TPL = os.path.join(HERE, "dashboard_template.html")
# --cdn is a flag for this one run and is never stored. --inline is accepted and is the default.
CDN = "--cdn" in sys.argv[1:]
_ARGS = [a for a in sys.argv[1:] if a not in ("--cdn", "--inline")]
OUT = _ARGS[0] if _ARGS else os.path.join(HERE, "index.html")

S, E = "/*__REVIEW_DATA__*/", "/*__END__*/"

# The template is a *cache* in the workspace folder, refreshed by the skill's Step 0. When
# that sync cannot run - the Cowork sandbox does not mount the plugin directory - the copy
# here silently lags the installed plugin, and a missing feature reads as a design choice.
# So the template carries a version marker and this script checks it.
#
# Abort, never warn. A template of another version than this script is a mixed set of copies.
# The page it built used to ship with old wiring, so the run stops and the copies are refreshed.
# The review itself is unaffected: its procedure ships in SKILL.md with the plugin.
#__END_SHARED:pub-log-migration__
TEMPLATE_VERSION = "v23"

#__SHARED:pub-version-check__
def check_template_version(tpl):
    m = re.search(r"layout template (v\d+)", tpl)
    found = m.group(1) if m else None
    if found == TEMPLATE_VERSION:
        return
    sys.exit("ABORT: the workspace copies are out of date. The dashboard template is %s and this "
             "script expects %s, so the files come from different plugin versions and the page "
             "would be wrong or would load code from the internet. No page was written. Copy the "
             "plugin's asset files into the workspace folder again, all four of them, then publish "
             "again." % (found or "unversioned", TEMPLATE_VERSION))
#__END_SHARED:pub-version-check__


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

#__SHARED:pub-strip-comments__
def strip_comments(tpl):
    """Drop every comment from the published page except the two data sentinels.

    The widget payload has to be read and reproduced whole, and comments are dead bytes in it
    (Procore field run 2026-10-07: 101 KB render, ~45 KB template). The source template keeps
    its comments. Run after the version check, which reads a marker held in a comment.
    Three kinds go: HTML comments, whole-line // comments, and /* */ comments. End-of-line //
    is not scanned: a // inside a URL string is not a comment, so the source keeps such
    comments on their own lines. The /* */ scan reads quoted strings first and leaves them
    whole, so a /* or // inside a string survives. The sentinels S and E are /* */ and stay.
    """
    tpl = re.sub(r"<!--.*?-->[ \t]*\n?", "", tpl, flags=re.S)
    tpl = re.sub(r"^[ \t]*//[^\n]*\n", "", tpl, flags=re.M)

    def block(m):
        if m.group(1) or m.group(0) in (S, E):
            return m.group(0)
        return "\0"

    tpl = re.sub(r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|/\*.*?\*/""", block, tpl, flags=re.S)
    tpl = re.sub(r"^[ \t]*\0[ \t]*\n", "", tpl, flags=re.M)
    return tpl.replace("\0", "")
#__END_SHARED:pub-strip-comments__

#__SHARED:pub-assets__
# The shell names its stylesheet with a data-dash link tag and its script with a loader: an
# inline <script id="dash-loader"> that creates the dashboard script by code, because the chat
# widget never runs a <script src> written in the page, but does run one added by code. Every run
# inlines the asset bytes by default, pinned shell or not. A pinned link or loader stays a CDN
# load only when this run passed --cdn, and an unpinned one (a __PIN_ token left in it) is
# inlined even then. The default page therefore carries no loader code at all.
ASSET_TAG = re.compile(r'<link\b[^>]*\bdata-dash="css"[^>]*>'
                       r'|<script\b[^>]*\bid="dash-loader"[^>]*>.*?</script>', re.S)


def fill_assets(tpl, inline):
    """Replace each unpinned (or, with `inline`, every) asset tag by the asset's own bytes.
    A run passes inline=True unless it asked for --cdn, so a pinned tag or loader stays only on --cdn.

    The bytes are the same dashboard.css and dashboard.js a pin serves, with the same comment
    strip the shell gets, because an inlined page passes through a turn like any other. The
    CDN copy is served unstripped, as pinned. A missing asset aborts: a workspace copy that
    lags the plugin is stale, and a page with no code is worse than no page.
    """
    def one(m):
        kind = "css" if m.group(0).startswith("<link") else "js"
        if "__PIN_" not in m.group(0) and not inline:
            return m.group(0)
        name = "dashboard." + kind
        try:
            with open(os.path.join(HERE, name), encoding="utf-8") as fh:
                body = strip_comments(fh.read())
        except OSError:
            sys.exit("ABORT: %s is missing beside this script. Step 0 copies it from the plugin "
                     "assets. Restore it from there and retry." % name)
        tag = "style" if kind == "css" else "script"
        return "<%s>\n%s</%s>" % (tag, body if body.endswith("\n") else body + "\n", tag)

    return ASSET_TAG.sub(one, tpl)
#__END_SHARED:pub-assets__


def main():
    log = json.load(open(LOG, encoding="utf-8"))
    tpl = open(TPL, encoding="utf-8").read()

    # Stops the run, and writes no page, when the workspace copies are of different versions.
    check_template_version(tpl)
    tpl = strip_comments(tpl)

    # The two asset files are filled in after the strip, and stripped the same way on their own, so
    # an inlined page carries no more bytes than the single-file template did.
    tpl = fill_assets(tpl, not CDN)

    if tpl.count(S) != 1 or tpl.count(E) != 1:
        sys.exit("ABORT: template sentinels missing or duplicated. Do not "
                 "regenerate the template - restore it and retry.")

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
