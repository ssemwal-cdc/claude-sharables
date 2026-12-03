#!/usr/bin/env python3
"""Publish the Procore open items dashboard.

Reads the review log beside this script, injects it into dashboard_template.html, and writes
index.html, whose contents are then rendered inline with show_widget.

The template holds the entire layout and all behaviour. This script only ever
replaces the data block between the sentinels. Nothing here generates HTML, so
the dashboard cannot drift between runs.

The layout is split in three: dashboard_template.html is the shell (markup, data block, guard),
and dashboard.css and dashboard.js are the code. Both files are inlined by default, because the chat widget never
runs a <script src> written in the page. --inline says the same and changes nothing. --cdn is
the opt-in: a pinned tag stays a CDN tag. It is off by default and not for a normal run. The
flag is never stored.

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
TEMPLATE_VERSION = "v25"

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
SKIPPED_KEYS = ("key", "id", "pid", "cid", "kind", "subtype", "toolId", "wf", "type", "doc",
                "vendor", "projLabel", "amt", "due", "verdict", "head", "att", "carried",
                "hist", "cause")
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
    tpl = open(TPL, encoding="utf-8").read()

    # Stops the run, and writes no page, when the workspace copies are of different versions.
    check_template_version(tpl)

    # The page is read once and handed to show_widget byte for byte, so every byte the reader
    # does not need is render cost. Comments are for maintainers; strip them from the OUTPUT
    # only. After the version check, because the version marker lives in a comment. Before
    # injection, so the data block is never touched. The sentinels are /* */ and the
    # __complete div is markup, so neither is a comment here.
    tpl = strip_comments(tpl)

    # The two asset files are filled in after the strip, and stripped the same way on their own, so
    # an inlined page carries no more bytes than the single-file template did.
    tpl = fill_assets(tpl, not CDN)

    if tpl.count(S) != 1 or tpl.count(E) != 1:
        sys.exit("ABORT: template sentinels missing or duplicated. Do not "
                 "regenerate the template - restore it from the plugin assets and retry.")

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

# retired: see actionable-retired/procore-open-items-review/publish_dashboard.cut.py, review-only-mode

    cap_details(items)

    # A skipped row is one line and a head: no facts, detail, context or verbs. Cuts the bytes
    # the render pays for rows nobody acts on.
    items = [({k: i[k] for k in SKIPPED_KEYS if k in i} if i["verdict"] == "skipped" else i)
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
