#!/usr/bin/env python3
"""Run the executable code that lives inside the skills.

`validate.py` checks the repo's shape. This checks the behaviour of the six
pieces of real logic the skills carry, and it extracts each one **from
`SKILL.md` itself** rather than from a copy - so what runs here is exactly what
an agent will paste into a page.

Covered:

  1. NetSuite `__page`   - PDF layout rebuilt from pdf.js geometry: columns line
                           up across rows, barcode and long-digit rows dropped.
  2. NetSuite `__pages`  - size-budgeted extraction: whole pages only, never
                           split, degrades to one-per-call on a big page.
  3. Procore  `__gate`   - the actionability fan-out returns three distinct
                           states. This is the safety property: a failed request
                           must never read as "no workflow instance", which the
                           execute step treats as already-actioned.
  4. publish_dashboard   - a CCO without a resolved wfId is demoted to `ungated`
                           with no response buttons, rather than falling back to
                           the package id.
  5. Procore  `__sniff`  - attachment bytes are classified before parsing. A
                           workbook or an image must never sniff as `pdf`, and an
                           expired S3 body must be its own state - folding those
                           together is what left whole formats unread.
  6. Procore  `__read_workbook` - the openpyxl download-fallback reader: workbook reads
                           are budgeted by whole sheets, include hidden sheets, drop
                           long-digit rows without taking the real row beside them, and
                           read an unevaluated formula as blank, never 0.
  7. template version   - retired with the run-time refusal: one file cannot mix versions.
                           Its place is taken by 30-35.
  8. PO identity rules  - the NetSuite SKILL.md resolves a bill's PO from the
                           transaction linkage, not from the typed `custbody3`
                           reference. Guards the exact queries whose absence
                           produced false "coded to the wrong PO" flags.
  9. NetSuite `poLine`  - the dashboard keeps linked / unlinked / failed distinct,
                           so an unconfirmed PO cannot render as confirmed.
 10. Step 0 write states - the workspace write keeps kept / refused / not attempted
                           distinct, so a run cannot announce that state will not
                           persist without having tried to write it.
 12. Custom tool subtype - a GenericToolItem's record link and cost fields come from
                           its own custom tool, and an unmapped subtype gets no link and no
                           `clear` verdict rather than another tool's id.
 13. Large render       - a 62-item dashboard stays inside one default file read on both
                           axes: under 2,000 lines and no single very long line. Rendering
                           means reproducing the file through a tool call, so a file that
                           cannot be read cannot be rendered at all.
 14. Login states       - Procore's authentication rung keeps authenticated / email-only /
                           wall distinct, states the email step as permitted rather than as
                           an exception under a ban, and forbids reporting that a later
                           scheduled window will retry an expired session.
 11. Commitment kind    - a `com` item without a wfType is demoted to `ungated`
                           rather than defaulting to one of the two commitment
                           collections. Both are valid workflowable types, so the
                           wrong one with the right id returns an empty instance,
                           which the execute step reads as already-actioned.
 15. `tied` verdict     - the fifth verdict survives publish, obeys the same
                           demotions as every other verdict, and is not folded
                           into the compact skipped rows (widget.html is gone).
 16. Carried attachments - `supportCarried` (files read on an earlier run, not
                           reopened this run) survives publish as its own field,
                           and never merges into `supportRead`, whose contract is
                           the files the run that set the verdict opened and
                           parsed. Also renders under its own label, proven by
                           actually executing the template's itemRow(), not by
                           grepping its source for the field name.
 17. NetSuite multi-file  - a clear bill's carry is decided by every attached
     carry                 file's id (`attachmentFiles`), not by the single
                           `attachmentFile` the figures are checked against. A
                           whole-entry carry keeps `attachmentFiles` as the
                           verdict-setting review left it, never this run's own
                           (empty) opens. Connector mode's blind spot - it only
                           ever sees the named-field file - is named, not fixed.
 18. Verdict render guard - every verdict the publish allowlist accepts renders
                           its own branch in both templates' real itemRow(),
                           never the bare `else`/ternary fallback that renders
                           `clear`. Closes `no-guard-on-render-fallback`, a
                           dropped verdict branch defaulting silently to clear.
 19. Procore `__read_docx` - the stdlib-only Word attachment reader: paragraph
                           and table-cell text extracted in document order, and
                           a non-ZIP, a ZIP with no word/document.xml, and a
                           legacy OLE2 .doc all come back `unsupported` rather
                           than raising.
 20. Procore fetch timeouts - every `fetch(` in a javascript block of the Procore
                           SKILL.md passes `signal: AbortSignal.timeout(...)`. Names
                           each offender by line. A call with no signal can hang the
                           whole Claude in Chrome call (the 2026-10-09 incident).
 21. Procore `__deadline` - the whole-call deadline helper. It returns within the
                           deadline when a task never settles, marks unfinished and
                           unstarted tasks `failed`, keeps a finished `ok` and `empty`
                           as they are, and returns at once when everything settles.
 22. Step 3 previous read - Step 3 names the previous-requisition read,
                           `GET /rest/v1.1/requisitions/<previous_requisition_id>`,
                           inside the pool/deadline shape.
 23. Mid-run stop rule  - presence only. The Procore SKILL.md has a line that tells the
                           run to stop after a stuck call.
 24. NetSuite `history-open` - the third NetSuite verdict (owner ruling 2026-10-12): publish
                           accepts it, the page gives it its own row class, tile and PO
                           warning, sorts it between flagged and clear, and both shared
                           verdict checks see it.
 25. Guard banners       - the integrity guard in each shell, run on a virtual clock. A whole
                           inline page draws no banner; a page whose code never sets
                           __dashOK gets one after 1.5 s; a CDN tag error, a slow CDN, a cut-off
                           page and both loaded with the code failed each draw their own banner.
                           A banner hides the page body and names no network fault unless the
                           CDN is the cause.
 26. Guard late paths    - a CDN tag that fails before the guard starts draws its banner at
                           once; a timeout banner clears and .wrap returns when the code later
                           sets __dashOK, inline and CDN.
 27. Shell assets        - shared_blocks' verdict check fails a shell (data-dash= tags) that
                           has no dashboard.js beside it.
 28. Pinned shell       - a shipped pinned shell, published with --cdn, writes exactly its one
                           pinned stylesheet link (integrity, crossorigin) and no script tag, and
                           no asset bytes, at an empty and a full-size queue. An --inline control
                           holds the code. The script is created by code (case 35).
 29. Default inline     - a shipped pinned shell, published with no flag, inlines its stylesheet
                           and script: no data-dash tag, no CDN URL, every code line in the page.
                           --inline publishes the same page byte for byte.
 30. Item history labels - each row's New, Changed, `since` and Unchanged label on both dashboards
                           (owner ruling 2026-11-30), with publish's `hist` key. The clock is pinned
                           and the zone is UTC. Grouped Procore skips keep their counts and the
                           Read and Carried lists. A log with no history fields still publishes.
 31. Stamp on publish  - a successful publish sets lastPublishedRunTime to lastRunTime on both
                           dashboards, at an empty and a full queue. An equal stamp is not written
                           again. An aborted run writes no page and leaves the log unchanged. A log
                           that refuses the stamp write still publishes, with a stderr note.
 32. Demoted last verdict - the last review's verdict goes through the same demotion as this run's,
                           so a row demoted on every run never reads Changed (Procore). NetSuite's
                           history-open with no warning publishes as flagged, and a different last
                           verdict stays as the log has it.
 33. First review line  - the footer's first-run line is exactly "First review: labels start with
                           the next run." on both dashboards.
 34. Skip lead line     - Procore's skipped section leads with "Grouped by cause." and no "open a
                           cause" clause.
 35. CDN script by code - the --cdn page's guard creates the dashboard script by code and attaches
                           it: its src is the commit-pinned dashboard.js URL, its integrity is
                           sha384 of 64 base64 characters, its crossOrigin is anonymous. Read in
                           the harness at the widget's state (readyState complete).
 36. CDN banner paths   - the created script's error event draws the one CDN banner, which names
                           cdn.jsdelivr.net and hides .wrap. A script that never reports, with
                           __dashOK unset, draws it at the guard's 8 s CDN wait, not before.
 37. Default no script  - control: the default publish has no code that creates a script, and the
                           --cdn page's inline scripts run in the harness with no error.
 38. Lone script      - the shipped publish script is the whole run: copied alone into an
                           empty folder beside its log, it publishes at an empty and a full-size
                           queue, default and --cdn. Stale files left beside it are never read.
 39. Generated section - scripts/build_page.py writes the page into a section of each shipped
                           publish script. `shared_blocks.py --check` names a stale section, and
                           `--sync` rebuilds it. Each script carries exactly one section.
 40. Build keeps text  - comment openers inside strings, a multi-line template literal, a lone
                           quote in text and a regex literal survive the build byte for byte.
                           A `'''` and a trailing backslash in the sources are refused by name.
 41. Shipped limits    - the publish script stays under 2,000 lines, each line under 2,000 chars.
 42. Step 0, one file  - Step 0 copies and compares publish_dashboard.py only, and names the
                           three old files as left behind by an older version.
 43. No SHARED marker  - no `__SHARED:` text sits inside the generated section or a page.
 44. Procore cut, fields - a published Procore row carries none of step, subtype or key.
                           The page never reads them.
 45. Procore cut, rules  - wf stays on com and cco rows only, wfId goes only when it equals id, an
                           empty att or carried goes, and campus and bldg go unless the name has its
                           own " · " (then the row keeps both).
 46. Procore cut, render - with the cut fields put back, the page renders the same rows, links and
                           labels, and the 62-item page is smaller with the cut.

Usage:  python3 scripts/test_skill_code.py
Needs node on PATH for 1-3, 16, 18, 21, 25, 30, 33, 34, 35-37 and 46; those are skipped with a notice if it is missing.
"""
import ast, atexit, json, os, re, shutil, stat, subprocess, sys, tempfile, time, uuid
from html.parser import HTMLParser

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NS = os.path.join(REPO, "plugins/netsuite-approval-review/skills/"
                        "netsuite-approval-double-check")
PC = os.path.join(REPO, "plugins/procore-open-items-review/skills/"
                        "procore-open-items-review")

failures = []


def check(name, ok, detail=""):
    # The label starts the line: bin/red-run's classifier reads a column-0 FAIL as an assertion.
    print(("PASS  " if ok else "FAIL  ") + name + (("  - " + str(detail)) if detail and not ok else ""))
    if not ok:
        failures.append(name)


def js_block(path, needle):
    """Pull the ```javascript block containing `needle` out of a SKILL.md."""
    src = open(path, encoding="utf-8").read()
    blocks = [b for b in re.findall(r"```javascript\n(.*?)```", src, re.S) if needle in b]
    if not blocks:
        sys.exit("ABORT: no javascript block containing %r in %s. The test "
                 "extracts from SKILL.md on purpose - if the block moved or was "
                 "renamed, fix this test rather than duplicating the code." % (needle, path))
    return blocks[0]


def py_block(path, needle):
    """Pull the ```python block containing `needle` out of a SKILL.md."""
    src = open(path, encoding="utf-8").read()
    blocks = [b for b in re.findall(r"```python\n(.*?)```", src, re.S) if needle in b]
    if not blocks:
        sys.exit("ABORT: no python block containing %r in %s. The test "
                 "extracts from SKILL.md on purpose - if the block moved or was "
                 "renamed, fix this test rather than duplicating the code." % (needle, path))
    return blocks[0]


# Temp files follow test-temp-standard: one temp root per repo, one run folder per test run
# named <pid>-<UUID>, and every helper takes its folder from the run folder. The first request
# of a run removes sibling run folders older than a day; newer ones belong to parallel runs.
TEMP_ROOT = os.path.join(tempfile.gettempdir(), "claude-sharables-tests")
DAY = 86400
_RUN = None


def _sweep_old_runs(root, own, now, max_age=DAY):
    """Remove the sibling run folders under `root` that are older than `max_age` seconds at
    `now`. The clock is an argument, so a test fixes it. `own` is this run's folder name."""
    if not os.path.isdir(root):
        return
    for name in os.listdir(root):
        p = os.path.join(root, name)
        if name == own or not re.fullmatch(r"\d+-[0-9a-f-]{36}", name) or not os.path.isdir(p):
            continue
        if now - os.path.getmtime(p) > max_age:
            shutil.rmtree(p, ignore_errors=True)


def _run_folder():
    global _RUN
    if _RUN is None:
        own = "%d-%s" % (os.getpid(), uuid.uuid4())
        os.makedirs(TEMP_ROOT, exist_ok=True)
        _sweep_old_runs(TEMP_ROOT, own, time.time())
        _RUN = os.path.join(TEMP_ROOT, own)
        os.makedirs(_RUN)
        atexit.register(shutil.rmtree, _RUN, True)
    return _RUN


def run_node(script):
    p = os.path.join(_run_folder(), "node-%s.js" % uuid.uuid4().hex)
    with open(p, "w", encoding="utf-8") as f:
        f.write(script)
    try:
        r = subprocess.run(["node", p], capture_output=True, encoding="utf-8", timeout=60)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    finally:
        os.unlink(p)


def extract_fn(src, name):
    """Pull one top-level `function NAME(...) { ... }` (or `var NAME=function(...) { ... }`,
    NetSuite's `money`) out of a template's inline <script>, by brace balancing rather than
    a line range, so the extraction survives the function moving. Used to render a real row
    with real functions, instead of grepping the template's source text for the strings a
    render is supposed to use."""
    m = re.search(r"function\s+" + re.escape(name) + r"\s*\(|"
                  r"var\s+" + re.escape(name) + r"\s*=\s*function\s*\(", src)
    if not m:
        sys.exit("ABORT: no function %r in the template - fix this test if it moved "
                  "or was renamed." % name)
    i = src.index("{", m.start())
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
    sys.exit("ABORT: unbalanced braces extracting %r" % name)


# A published page is built into publish_dashboard.py from three source files: the shell (markup,
# data block and guard), its stylesheet and its script. A run needs only the publish script. A test
# copies all four so it can rebuild the page and read the file that holds the thing.
ASSET_FILES = ("publish_dashboard.py", "dashboard_template.html", "dashboard.css", "dashboard.js")


def _copy_assets(root, d):
    for f in ASSET_FILES:
        shutil.copy(os.path.join(root, "assets", f), d)


def _asset(root, name):
    return open(os.path.join(root, "assets", name), encoding="utf-8").read()


def _page_src(root):
    """The shell, stylesheet and script together: every byte a published page is built from.
    Only a negative check reads this, so a string that moved to another file still counts."""
    return "\n".join(_asset(root, f) for f in ("dashboard_template.html", "dashboard.css",
                                               "dashboard.js"))


def render_item_row(tpl_path, item, fn_names=("esc", "money", "daysSince", "dueText",
                                               "recUrl", "itemRow"), call=None):
    """Render one dashboard row with the page's own itemRow() and its real
    dependencies (esc, money, daysSince, dueText, recUrl by default), executed by node.
    The functions are read from the dashboard.js beside `tpl_path`, the file that holds
    the page's code since the split. Returns the HTML string itemRow() actually produced -
    not a guess from the source text. `fn_names` and `call` adapt this same harness to a
    page whose itemRow() takes a different helper set or a second argument (NetSuite's
    classify()) - the harness, and the fact that it drives the page's own code, do not change."""
    src = open(os.path.join(os.path.dirname(tpl_path), "dashboard.js"), encoding="utf-8").read()
    fns = "\n".join(extract_fn(src, n) for n in fn_names)
    call_expr = call or ("itemRow(%s)" % json.dumps(item))
    harness = ("""
var REVIEW = {config:{company:"0", icrToolId:"0"}};
var CO=(REVIEW.config&&REVIEW.config.company)||"";
var ICR_TOOL=(REVIEW.config&&REVIEW.config.icrToolId)||"";
var ACCT="0";
""" + fns + """
console.log(""" + call_expr + """);
""")
    rc, out, err = run_node(harness)
    if rc != 0:
        sys.exit("ABORT: itemRow() render failed: %s" % (err or out))
    return out


# ---------------------------------------------------------------- 1. extractor
def test_extractor():
    body = js_block(os.path.join(NS, "SKILL.md"), "__page")
    # drop the pdf.js import/worker lines - not runnable outside a browser
    body = "\n".join(l for l in body.split("\n") if not l.startswith(
        ("const m =", "window.__pj", "const wt", "m.GlobalWorkerOptions")))
    body = body.replace("'ready'", "")
    # feed items straight in instead of going through a real pdf.js page
    body = body.replace(
        "const c = await (await window.__doc.getPage(n)).getTextContent();",
        "const c = n;")
    harness = r"""
var window = {};
""" + body + r"""
const mk = (str,x,y) => ({str, width: str.length*3.42, transform:[0,0,0,0,x,y]});
const page = { items: [
  mk('Electricity Supply Charge', 40, 700), mk('11,739 kWh', 220, 700), mk('$737.99', 400, 700),
  mk('Capacity Charge',           40, 685), mk('6.57 kW X 10.11236', 220, 685), mk('$66.44', 400, 685),
  mk('0110110101101011011010',    40, 200),   // barcode - must drop
  mk('123456789012345678901234',  40, 180),   // remittance digits - must drop
  mk('   ',                       40, 160),   // whitespace only - must drop
]};
(async () => {
  const out = await window.__page(page);
  const rows = out.split('\n');
  console.log(JSON.stringify({
    rows: rows.length,
    barcodeGone: !out.includes('011011'),
    remitGone: !out.includes('123456789012'),
    amtAligned: rows[0].indexOf('$737.99') === rows[1].indexOf('$66.44'),
    basisAligned: rows[0].indexOf('11,739') === rows[1].indexOf('6.57'),
  }));
})();
"""
    rc, out, err = run_node(harness)
    if rc != 0:
        check("extractor runs", False, err.splitlines()[0] if err else "non-zero exit")
        return
    r = json.loads(out)
    check("extractor: two data rows survive the filter", r["rows"] == 2, "got %s" % r["rows"])
    check("extractor: barcode row dropped", r["barcodeGone"])
    check("extractor: long-digit row dropped", r["remitGone"])
    check("extractor: amount column aligns across rows", r["amtAligned"])
    check("extractor: basis column aligns across rows", r["basisAligned"])


# ------------------------------------------------------------- 2. page budget
def test_page_budget():
    body = js_block(os.path.join(NS, "SKILL.md"), "__pages")
    harness = r"""
var window = {};
""" + body + r"""
async function run(sizes){
  window.__doc = {numPages: sizes.length};
  window.__page = async n => 'x'.repeat(sizes[n-1]);
  let calls = 0, from = 1, per = [];
  while (from) {
    const r = await window.__pages(from);
    calls++; per.push((r.text.match(/--- page /g)||[]).length); from = r.next;
    if (calls > 20) return {runaway:true};
  }
  return {calls, per};
}
(async () => {
  console.log(JSON.stringify({
    small:     await run([800,900,850]),
    oversized: await run([9000]),
    mixed:     await run([9000,500,500]),
    medium:    await run([1500,1500,1500,1500,1500]),
  }));
})();
"""
    rc, out, err = run_node(harness)
    if rc != 0:
        check("page budget runs", False, err.splitlines()[0] if err else "non-zero exit")
        return
    r = json.loads(out)
    check("page budget: three small pages collapse to one call",
          r["small"]["calls"] == 1, "got %s calls" % r["small"]["calls"])
    check("page budget: an oversized page returns alone and uncut",
          r["oversized"]["calls"] == 1 and r["oversized"]["per"] == [1])
    check("page budget: never splits a page",
          all(p >= 1 for p in r["mixed"]["per"]) and not r["mixed"].get("runaway"))
    check("page budget: terminates", not r["medium"].get("runaway"))


# --------------------------------------------------------------- 3. gate states
def test_gate_states():
    body = js_block(os.path.join(PC, "SKILL.md"), "__gate")
    harness = r"""
var window = {};
""" + body + r"""
global.fetch = async function(u){
  // URLSearchParams percent-encodes the brackets, so parse rather than split on a literal.
  const id = new URLSearchParams(u.split('?')[1]).get('filters[workflowable_object_id]');
  if (id === '2') return {ok:false, status:429};          // rate limited
  if (id === '3') return {ok:true, json: async()=>[]};    // genuinely no instance
  if (id === '4') throw new Error('network down');
  return {ok:true, json: async()=>[{
    user_permissions:{can_respond: id === '1'},
    current_step_occurrence:{name:'FA Review', due_at:'2026-08-20',
                             available_responses:['Approve']}}]};
};
(async () => {
  const rows = [1,2,3,4,5].map(n => ({key:'k'+n, pid:'999', id:String(n), type:'GenericToolItem'}));
  const out = await window.__gate(rows, 3);
  const by = k => out.find(r => r.key === k);
  console.log(JSON.stringify({
    total: out.length,
    rateLimitIsFailed: by('k2') && by('k2').state === 'failed',
    throwIsFailed:     by('k4') && by('k4').state === 'failed',
    emptyIsEmpty:      by('k3') && by('k3').state === 'empty',
    canRespondHonoured: by('k1').can === true && by('k5').can === false,
  }));
})();
"""
    rc, out, err = run_node(harness)
    if rc != 0:
        check("gate fan-out runs", False, err.splitlines()[0] if err else "non-zero exit")
        return
    r = json.loads(out)
    check("gate: every item accounted for", r["total"] == 5, "got %s" % r["total"])
    check("gate: a 429 is `failed`, never `empty`", r["rateLimitIsFailed"])
    check("gate: a thrown request is `failed`", r["throwIsFailed"])
    check("gate: a genuine no-instance is `empty`", r["emptyIsEmpty"])
    check("gate: can_respond is read correctly", r["canRespondHonoured"])
# ------------------------------------------------------------- 5. byte sniffing
def test_sniff():
    body = js_block(os.path.join(PC, "SKILL.md"), "__sniff")
    harness = r"""
var window = {};
""" + body + r"""
const buf = a => new Uint8Array(a).buffer;
// pad past the 512-byte printable-ASCII probe so the magic number is what decides
const pad = a => buf(a.concat(Array(600).fill(0x41)));
const asc = s => buf([...Buffer.from(s)]);
const cases = [
  ['pdf',      pad([0x25,0x50,0x44,0x46,0x2D,0x31,0x2E,0x36]), 'pdf'],
  ['xlsx',     pad([0x50,0x4B,0x03,0x04,0x14,0x00,0x06,0x00]), 'zip'],
  ['xls',      pad([0xD0,0xCF,0x11,0xE0,0xA1,0xB1,0x1A,0xE1]), 'ole2'],
  ['png',      pad([0x89,0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A]), 'image'],
  ['jpeg',     pad([0xFF,0xD8,0xFF,0xE0,0x00,0x10,0x4A,0x46]), 'image'],
  ['gif',      pad([0x47,0x49,0x46,0x38,0x39,0x61,0x01,0x00]), 'image'],
  ['tiff-le',  pad([0x49,0x49,0x2A,0x00,0x08,0x00,0x00,0x00]), 'image'],
  ['tiff-be',  pad([0x4D,0x4D,0x00,0x2A,0x00,0x00,0x00,0x08]), 'image'],
  ['webp',     pad([0x52,0x49,0x46,0x46,0x24,0x00,0x00,0x00]), 'image'],
  ['s3-xml',   asc('<?xml version="1.0"?><Error><Code>AccessDenied</Code></Error>'), 's3error'],
  ['s3-bare',  asc('<Error><Code>ExpiredToken</Code></Error>'), 's3error'],
  ['csv',      asc('Description,Scheduled Value\nElectrical,10849586.00\n'), 'text'],
  ['binary',   buf([0x00,0x01,0x02,0x03,0xDE,0xAD,0xBE,0xEF,0x7F,0x80,0x91,0xA2]), 'unknown'],
];
const bad = cases.filter(([n,b,want]) => window.__sniff(b) !== want).map(([n]) => n);
console.log(JSON.stringify({
  bad: bad,
  total: cases.length,
  // the three that carry the safety property, called out separately
  xlsxNotPdf:   window.__sniff(cases[1][1]) !== 'pdf',
  imageNotPdf:  window.__sniff(cases[3][1]) !== 'pdf',
  expiredIsOwn: window.__sniff(cases[9][1]) === 's3error',
}));
"""
    rc, out, err = run_node(harness)
    if rc != 0:
        check("sniff runs", False, err.splitlines()[0] if err else "non-zero exit")
        return
    r = json.loads(out)
    check("sniff: all %d magic-number cases" % r["total"], not r["bad"],
          "wrong: %s" % ", ".join(r["bad"]))
    # These three are the bug this was written for: a workbook or an image fed to
    # pdf.js throws, and the old two-state rule read that throw as "expired, retry"
    # or as "a scanned image" - so whole formats went unread. They must never sniff
    # as `pdf`, and an expired link must be its own state rather than a non-PDF.
    check("sniff: a workbook is never `pdf`", r["xlsxNotPdf"])
    check("sniff: an image is never `pdf`", r["imageNotPdf"])
    check("sniff: an expired S3 body is `s3error`, not a non-PDF", r["expiredIsOwn"])


# ---------------------------------------------------------- 6. workbook reading
def test_sheets():
    """Spreadsheets moved out of the browser (download fallback, D53/no-filter-evasion
    cleanup). `__read_workbook` now runs in Python with openpyxl, so this test builds a
    real .xlsx with hidden sheets and an unevaluated formula, and runs the function
    extracted straight from SKILL.md against it."""
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        check("sheets runs", False, "openpyxl not installed - skipping")
        return
    from openpyxl import Workbook

    body = py_block(os.path.join(PC, "SKILL.md"), "__read_workbook")

    with tempfile.TemporaryDirectory() as td:
        xlsx_path = os.path.join(td, "test.xlsx")
        wb = Workbook()
        ws = wb.active
        ws.title = "Summary"
        ws.append(["Description", "Amount"])
        ws.append(["Electrical labour", 10849586])
        ws.append([None, None])                       # blank row, dropped
        ws.append(["Unevaluated", "=1+1"])             # formula never opened in Excel -> None
        ws2 = wb.create_sheet("Detail")
        for i in range(400):
            ws2.append(["L%d" % i, i * 1000])
        ws3 = wb.create_sheet("Hidden WS")
        ws3.sheet_state = "hidden"
        ws3.append(["Note", "Val"])
        ws3.append(["barcode", "000000000000000000000123456789012345"])
        ws3.append(["Real", 42])
        wb.save(xlsx_path)

        ns = {}
        exec(body, ns)  # noqa: S102 - trusted, repo-local SKILL.md
        read_workbook = ns["__read_workbook"]

        calls, all_text, n, split = 0, "", 0, False
        while True:
            r = read_workbook(xlsx_path, n)
            calls += 1
            if "--- sheet " not in r["text"]:
                split = True
            all_text += r["text"] + "\n"
            n = r["next"]
            if n is None or calls >= 10:
                break

    check("sheets: terminates", calls < 10, "ran %s calls" % calls)
    check("sheets: budgets whole sheets, never splits one", not split)
    # A superseded figure is exactly the thing that gets hidden rather than deleted,
    # so taking sheet 1 and stopping would miss the case this check exists for.
    check("sheets: hidden sheets are read", "--- sheet 3: Hidden WS ---" in all_text)
    check("sheets: long-digit row dropped",
          "000000000000000000000123456789012345" not in all_text)
    check("sheets: the real row beside it survives", "Real,42" in all_text)
    check("sheets: blank rows dropped", "\n,\n" not in all_text)
    check("sheets: figures intact", "Electrical labour,10849586" in all_text)
    check("sheets: unevaluated formula reads blank, never 0",
          "Unevaluated," in all_text and "Unevaluated,0" not in all_text)


# -------------------------------------------------------- 19. docx reading
def test_read_docx():
    """`__read_docx` lets a Procore run read a Word attachment it downloaded itself
    into the workspace folder, since Chrome cannot display .docx (ruled 2026-10-05).
    Stdlib only - zipfile plus an XML parser - mirroring `__read_workbook`'s own
    extraction. Contract: `text` (paragraphs, table cells included, joined by
    newlines) and `paragraphs` on a real docx; `{"state": "unsupported", ...}` -
    never a raised exception - for anything that is not one, including a legacy
    OLE2 .doc (D0 CF 11 E0) and a ZIP with no word/document.xml."""
    import zipfile

    body = py_block(os.path.join(PC, "SKILL.md"), "__read_docx")
    ns = {}
    exec(body, ns)  # noqa: S102 - trusted, repo-local SKILL.md
    read_docx = ns["__read_docx"]

    with tempfile.TemporaryDirectory() as td:
        # 1. a minimal real docx: two paragraphs + one table cell
        docx_path = os.path.join(td, "test.docx")
        document_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body>'
            '<w:p><w:r><w:t>First paragraph</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Second paragraph</w:t></w:r></w:p>'
            '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Table cell text</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
            '</w:body></w:document>'
        )
        with zipfile.ZipFile(docx_path, "w") as z:
            z.writestr("word/document.xml", document_xml)
        r = read_docx(docx_path)
        text = r.get("text", "")
        i1 = text.find("First paragraph")
        i2 = text.find("Second paragraph")
        i3 = text.find("Table cell text")
        check("docx: all three strings are present",
              i1 != -1 and i2 != -1 and i3 != -1, text)
        check("docx: paragraphs then the table cell, in document order", i1 < i2 < i3)
        check("docx: paragraph count is at least 2", r.get("paragraphs", 0) >= 2,
              "got %r" % r.get("paragraphs"))

        # 2. a legacy .doc (OLE2 magic number) is unsupported, never raises
        doc_path = os.path.join(td, "legacy.doc")
        with open(doc_path, "wb") as f:
            f.write(bytes([0xD0, 0xCF, 0x11, 0xE0]) + b"\x00" * 60)
        r = read_docx(doc_path)
        check("docx: a legacy OLE2 .doc is `unsupported`", r.get("state") == "unsupported", r)

        # 3. a ZIP with no word/document.xml (e.g. an xlsx) is unsupported
        other_zip = os.path.join(td, "notword.zip")
        with zipfile.ZipFile(other_zip, "w") as z:
            z.writestr("xl/workbook.xml", "<workbook/>")
        r = read_docx(other_zip)
        check("docx: a ZIP without word/document.xml is `unsupported`",
              r.get("state") == "unsupported", r)


# ------------------------------------------------------ 4. CCO ungated demotion
def test_cco_demotion():
    d = tempfile.mkdtemp()
    try:
        _copy_assets(PC, d)
        log = {
            "lastCompletedRun": "2026-08-13", "lastRunTime": "2026-08-13 11:00",
            "suppressed": 0, "config": {"company": "0", "icrToolId": "0"},
            "items": {
                "resolved": {"itemId": "111", "wfId": "999", "projectId": "9", "commitmentId": "8",
                             "kind": "cco", "type": "CCO", "docNo": "#002", "project": "A - B",
                             "counterparty": "X", "amount": 1000, "step": "FA Review",
                             "responses": ["Approve"], "verdict": "clear",
                             "head": "h", "facts": ["f"], "detail": "d"},
                "unresolved": {"itemId": "222", "projectId": "9", "commitmentId": "8",
                               "kind": "cco", "type": "CCO", "docNo": "#010", "project": "A - B",
                               "counterparty": "X", "amount": 2000, "step": "FA Review",
                               "responses": ["Approve"], "verdict": "clear",
                               "head": "h", "facts": ["f"], "detail": "d"},
                "tied_unresolved": {"itemId": "333", "projectId": "9", "commitmentId": "8",
                               "kind": "cco", "type": "CCO", "docNo": "#020", "project": "A - B",
                               "counterparty": "X", "amount": 3000, "step": "FA Review",
                               "responses": ["Approve"], "verdict": "tied",
                               "head": "h", "facts": ["f"], "detail": "d"},
            },
        }
        json.dump(log, open(os.path.join(d, "_procore_review_log.json"), "w"))
        out_html = os.path.join(d, "index.html")
        r = subprocess.run([sys.executable, os.path.join(d, "publish_dashboard.py"), out_html],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            check("publish script runs", False, (r.stderr or r.stdout).strip().splitlines()[-1:] or "")
            return
        blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/",
                         open(out_html, encoding="utf-8").read(), re.S).group(1)
        items = {i["doc"]: i for i in json.loads(blob)["items"]}
        ok = items["#002"]
        bad = items["#010"]
        bad_tied = items["#020"]
        check("cco: resolved wfId keeps its response buttons",
              ok["verdict"] == "clear" and ok["resp"] and ok["wfId"] == "999")
        check("cco: resolved wfId is distinct from the record id", ok["wfId"] != ok["id"])
        check("cco: workflow type is CommitmentChangeOrder, not the queue's item_type",
              ok["wf"] == "CommitmentChangeOrder", ok["wf"])
        check("cco: unresolved wfId is demoted to ungated", bad["verdict"] == "ungated", bad["verdict"])
        check("cco: unresolved wfId offers no response buttons", bad["resp"] == [])
        check("cco: demotion is announced, not silent", "wfId" in (r.stdout + r.stderr))
        check("cco: a tied item with no wfId is demoted to ungated too",
              bad_tied["verdict"] == "ungated", bad_tied["verdict"])
        check("cco: the demoted tied item offers no response buttons", bad_tied["resp"] == [])
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------------------- 11. commitment kind (`com`)
def test_commitment_kind():
    """A commitment must carry the queue's item_type, and must not be guessed without it.

    `com` covers PurchaseOrderContract and WorkOrderContract. Both are valid workflowable
    types, so the wrong one carrying the right id comes back 200 with zero rows rather than
    a 400 - and Step 8 reads an empty instance as "already actioned elsewhere, skip it". A
    live contract would be logged as done with no click, which is the CCO wrong-id failure
    one type along. Hence: fail closed, and say so.
    """
    d = tempfile.mkdtemp()
    try:
        _copy_assets(PC, d)
        base = {"projectId": "9", "kind": "com", "project": "A - B", "counterparty": "X",
                "amount": 1000, "step": "Financial Analyst Review",
                "responses": ["Approve", "Revise and Resubmit"], "verdict": "clear",
                "head": "h", "facts": ["f"], "detail": "d"}
        log = {
            "lastCompletedRun": "2026-08-28", "lastRunTime": "2026-08-28 09:00",
            "suppressed": 0, "config": {"company": "0", "icrToolId": "0"},
            "items": {
                "po": dict(base, itemId="111", commitmentId="111", docNo="#PO-1",
                           wfType="PurchaseOrderContract"),
                "wo": dict(base, itemId="222", commitmentId="222", docNo="#WO-1",
                           wfType="WorkOrderContract"),
                "untyped": dict(base, itemId="333", commitmentId="333", docNo="#UN-1"),
            },
        }
        json.dump(log, open(os.path.join(d, "_procore_review_log.json"), "w"))
        out_html = os.path.join(d, "index.html")
        r = subprocess.run([sys.executable, os.path.join(d, "publish_dashboard.py"), "--inline",
                            out_html], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            check("publish script runs on commitments", False,
                  (r.stderr or r.stdout).strip().splitlines()[-1:] or "")
            return
        page = open(out_html, encoding="utf-8").read()
        blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", page, re.S).group(1)
        items = {i["doc"]: i for i in json.loads(blob)["items"]}
        po, wo, un = items["#PO-1"], items["#WO-1"], items["#UN-1"]
        check("com: a purchase order contract keeps its response buttons",
              po["verdict"] == "clear" and po["resp"], po["verdict"])
        check("com: the queue's item_type survives as the workflow type",
              po["wf"] == "PurchaseOrderContract" and wo["wf"] == "WorkOrderContract",
              "%s / %s" % (po["wf"], wo["wf"]))
        check("com: the workflow id is the record's own id, never a second lookup",
              po.get("wfId", po["id"]) == po["id"] == "111", po.get("wfId", po["id"]))
        check("com: no wfType is demoted to ungated", un["verdict"] == "ungated", un["verdict"])
        check("com: an untyped commitment offers no response buttons", un["resp"] == [])
        check("com: the demotion is announced, not silent", "wfType" in (r.stdout + r.stderr))
        # The link's collection is the same fork. Getting it from `wf` rather than from `kind`
        # is what makes one kind able to address two collections at all.
        check("com (--inline page): the record link branches on the collection, not on kind alone",
              "work_order_contracts" in page and 'it.kind==="com"' in page)
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------- 38-43. the one-file publish script and its build
# Contract the builder implements (owner rulings 2026-11-30 and 2026-12-03). Every case here runs
# the build or the shipped script as a subprocess, so a missing build is a failed check, never an
# import error.
#   scripts/build_page.py <assets dir>  reads dashboard_template.html, dashboard.css and dashboard.js
#     in that folder, and rewrites the section between `#__BUILT:page__` and `#__END_BUILT:page__`
#     in that folder's publish_dashboard.py. Exit 0 on success.
#   A refusal exits non-zero, writes no section, and its output names the file and the cause:
#     `'''` in the content ....... the output holds "'''"
#     a trailing backslash ....... the output holds "trailing backslash"
#     the output never holds "Traceback".
#   The shipped publish script reads no other asset file at run time.
#   `shared_blocks.py --check` fails on a stale section, and its output names "BUILT:page" and the
#     script's path. `shared_blocks.py --sync` runs the build after the block sync.
BUILT_BEGIN = "#__BUILT:page__"
BUILT_END = "#__END_BUILT:page__"
BUILD = os.path.join(REPO, "scripts", "build_page.py")
# Source text a comment scanner must keep whole, and comments it must drop. The template literal's
# `//` line is the one a whole-line strip eats.
TRICKY_JS = ('var __t1 = "/* not a comment */ // nor this one";\n'
             "var __t2 = 'http://h//p';\n"
             "var __t3 = /^ · | · $/;\n"
             "var __t4 = `\n"
             "// a line inside a template literal\n"
             "/* text inside a literal */`;\n"
             "var __t5 = '/* no */';/* gone t */ var __t6 = \"data:x;//y /* z */\";\n"
             "/* gone block */\n"
             "// gone line\n")
TRICKY_CSS = ('.__t7{background:url("data:x;//y /* z */")}\n'
              "/* gone css */\n")
KEEP = ('var __t1 = "/* not a comment */ // nor this one";', "var __t2 = 'http://h//p';",
        "var __t3 = /^ · | · $/;", "// a line inside a template literal",
        "/* text inside a literal */`;",
        "var __t5 = '/* no */'; var __t6 = \"data:x;//y /* z */\";",
        '.__t7{background:url("data:x;//y /* z */")}', "<p>Don't</p>")
GONE = ("/* gone block */", "// gone line", "/* gone t */", "/* gone css */")
OLD_CODE_FILES = ("dashboard_template.html", "dashboard.css", "dashboard.js")


def _section(text):
    """The generated section's text, or None when the script carries no section."""
    b, e = text.find(BUILT_BEGIN), text.find(BUILT_END)
    return text[b:e] if b >= 0 and e > b else None


def _run_build(d):
    return subprocess.run([sys.executable, "-B", BUILD, d], capture_output=True, text=True,
                          timeout=120)


def _build_result(d):
    """The build's result on folder `d`. A script with no section has no build to run, so its
    publish runs on the same sources instead. A claim about the build is then judged on what the
    tree ships, and the old code's failure is a real one, never a missing file."""
    with open(os.path.join(d, "publish_dashboard.py"), encoding="utf-8") as f:
        built = BUILT_BEGIN in f.read()
    if built:
        return _run_build(d)
    return _publish_folder(d)[0]


def _build_copy(d):
    """Run the build in a temp copy before it publishes, when the copy's script carries a section.
    A copy with no section publishes from its own bytes, so a control on the old code runs as it
    always did. A failed build is a failed check, so a stale page cannot pass a control."""
    with open(os.path.join(d, "publish_dashboard.py"), encoding="utf-8") as f:
        if BUILT_BEGIN not in f.read():
            return
    r = _run_build(d)
    check("temp copy: the build runs and exits 0", r.returncode == 0,
          (r.stderr or r.stdout)[-200:])


def _folder(root, stem, log, names):
    """A temp folder holding the plugin's files `names` and one log. The caller removes it."""
    d = tempfile.mkdtemp(dir=_run_folder())
    for n in names:
        shutil.copy(os.path.join(root, "assets", n), d)
    with open(os.path.join(d, stem), "w", encoding="utf-8") as f:
        json.dump(log, f)
    return d


def _publish_folder(d, flags=()):
    """Publish from folder `d` alone. Nothing is copied in, so the run reads only what `d` holds."""
    out = os.path.join(d, "index.html")
    if os.path.exists(out):
        os.remove(out)
    r = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py")]
                       + list(flags) + [out], capture_output=True, text=True, timeout=60, cwd=d)
    html = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
    return r, html


def test_lone_script_publishes():
    """The shipped script is the whole run. Copied alone into an empty folder beside its log, it
    publishes the empty and the 62-item log, by default and with --cdn, exit 0. The default page
    holds the dashboard code."""
    for name, root, stem, full, empty in _shipped_cases():
        for size, log in (("empty", empty), ("full", full)):
            d = _folder(root, stem, log, ("publish_dashboard.py",))
            try:
                listing = sorted(os.listdir(d))
                check("%s lone script (%s): the folder holds only the script and its log"
                      % (name, size), listing == sorted(["publish_dashboard.py", stem]), listing)
                r, html = _publish_folder(d)
                check("%s lone script (%s): publishes with no flag, exit 0" % (name, size),
                      r.returncode == 0 and html != "", (r.stderr or r.stdout)[-200:])
                check("%s lone script (%s): the page holds the dashboard code" % (name, size),
                      "function recUrl" in html)
                r, html = _publish_folder(d, ("--cdn",))
                check("%s lone script (%s): publishes with --cdn, exit 0" % (name, size),
                      r.returncode == 0 and html != "", (r.stderr or r.stdout)[-200:])
            finally:
                shutil.rmtree(d, ignore_errors=True)


def test_lone_script_ignores_stale_siblings():
    """Files an older version left beside the script are never read. A stale template, stylesheet
    and script each carry a poison word. The page publishes with exit 0 and holds none of it."""
    poison = "STALE-POISON-WORD"
    for name, root, stem, full, empty in _shipped_cases():
        for size, log in (("empty", empty), ("full", full)):
            d = _folder(root, stem, log, ("publish_dashboard.py",))
            try:
                with open(os.path.join(d, "dashboard_template.html"), "w", encoding="utf-8") as f:
                    f.write("<!doctype html>\n<p>%s</p>\n" % poison)
                with open(os.path.join(d, "dashboard.css"), "w", encoding="utf-8") as f:
                    f.write('.stale{content:"%s"}\n' % poison)
                with open(os.path.join(d, "dashboard.js"), "w", encoding="utf-8") as f:
                    f.write('var __stale = "%s";\n' % poison)
                r, html = _publish_folder(d)
                check("%s stale siblings (%s): the lone script publishes, exit 0" % (name, size),
                      r.returncode == 0, (r.stderr or r.stdout)[-200:])
                check("%s stale siblings (%s): the page is written" % (name, size), html != "")
                check("%s stale siblings (%s): the page holds none of the poison" % (name, size),
                      html != "" and poison not in html, poison in html)
            finally:
                shutil.rmtree(d, ignore_errors=True)


def _repo_copy(parts=("scripts", "plugins", "docs")):
    """A copy of the parts the checks read, with no git. A part is a folder or a root file. The
    caller removes it."""
    d = tempfile.mkdtemp(dir=_run_folder())
    for part in parts:
        src = os.path.join(REPO, part)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(d, part), ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(src, os.path.join(d, part))
    return d


def _check_run(d):
    r = subprocess.run([sys.executable, "-B", os.path.join(d, "scripts", "shared_blocks.py"),
                        "--check"], capture_output=True, text=True, timeout=120, cwd=d)
    return r.stdout + r.stderr


def test_generated_section_is_current():
    """A section that no longer matches its sources fails --check, and the output names it.
    Controls: an unedited copy names no section, and so does an edited copy after --sync, which runs
    the build. Both shipped sections are edited in one copy, so one check run names both. The copy
    has no git, so its pins fail for their own reason. Only the named section is read here, never
    the exit code."""
    d = _repo_copy()
    try:
        out = _check_run(d)
        check("section: an unedited copy names no generated section", "BUILT:page" not in out,
              out[-200:])
        for name, root, *_ in _shipped_cases():
            css = os.path.join(d, os.path.relpath(root, REPO), "assets", "dashboard.css")
            with open(css, encoding="utf-8") as f:
                text = f.read()
            with open(css, "w", encoding="utf-8") as f:
                f.write(text.replace("{", "{ ", 1))
        out = _check_run(d)
        for name, root, *_ in _shipped_cases():
            script = os.path.join(os.path.relpath(root, REPO), "assets", "publish_dashboard.py")
            check("%s section: a one-byte css edit fails --check and names its section" % name,
                  "BUILT:page" in out and script.replace(os.sep, "/") in out.replace(os.sep, "/"),
                  out[-300:])
        subprocess.run([sys.executable, "-B", os.path.join(d, "scripts", "shared_blocks.py"),
                        "--sync"], capture_output=True, text=True, timeout=120, cwd=d)
        out = _check_run(d)
        check("section: after --sync the copy names no generated section", "BUILT:page" not in out,
              out[-300:])
    finally:
        shutil.rmtree(d, ignore_errors=True)


# What validate.py reads. The copy it runs on has no git, so its pin and version checks fail there.
VALIDATE_PARTS = (".claude-plugin", ".github", "CLAUDE.md", "README.md", "decisions", "docs",
                  "findings", "gaps", "plugins", "scripts")
BUILD_INPUTS = ("dashboard_template.html", "dashboard.css", "dashboard.js")


def _validate_notes(d):
    """validate.py run on the copy d. Returns its output, and the notes it printed without their
    `note: ` prefix. Only the notes are read: the exit code is not, because the copy fails its pins."""
    r = subprocess.run([sys.executable, "-B", os.path.join(d, "scripts", "validate.py")],
                       capture_output=True, text=True, encoding="utf-8", timeout=300, cwd=d,
                       env=dict(os.environ, PYTHONUTF8="1"))
    out = r.stdout + r.stderr
    return out, [l[len("note: "):] for l in out.splitlines() if l.startswith("note: ")]


def test_validate_asset_note_skips_build_inputs():
    """validate.py notes an asset that SKILL.md never names. The one-file publish's build inputs
    reach the page through the build, not through SKILL.md, so the note must not name them. Control:
    a stray foo.txt beside them is still noted. That proves the notes printed, so a missing note
    cannot pass by accident. Runs on a copy of the repo, for both shipped skills."""
    skills = (("netsuite", NS), ("procore", PC))
    d = _repo_copy(VALIDATE_PARTS)
    try:
        for name, root in skills:
            assets = os.path.join(d, os.path.relpath(root, REPO), "assets")
            held = [f for f in BUILD_INPUTS if os.path.isfile(os.path.join(assets, f))]
            check("%s validate: the copy's assets hold the three build inputs (scope)" % name,
                  len(held) == len(BUILD_INPUTS), held)
            with open(os.path.join(assets, "foo.txt"), "w", encoding="utf-8") as f:
                f.write("stray\n")
        out, notes = _validate_notes(d)
        check("validate asset note: the run prints its notes, with no traceback (scope)",
              bool(notes) and "Traceback" not in out, out[-300:])
        for name, root in skills:
            skill = os.path.basename(root)
            check("%s validate: a stray foo.txt in assets is noted (control)" % name,
                  any("/%s] asset foo.txt is never referenced" % skill in n for n in notes),
                  [n for n in notes if "foo.txt" in n])
        for name, root in skills:
            skill = os.path.basename(root)
            for f in BUILD_INPUTS:
                named = [n for n in notes if "/%s] asset %s is never referenced" % (skill, f) in n]
                check("%s validate: %s is not noted as unreferenced" % (name, f), not named, named)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_each_shipped_script_has_one_section():
    """Each shipped publish script carries exactly one built section. With none, the build checks
    above would have no subject and pass by skipping."""
    for name, root, *_ in _shipped_cases():
        text = _asset(root, "publish_dashboard.py")
        check("%s script: exactly one %s" % (name, BUILT_BEGIN), text.count(BUILT_BEGIN) == 1,
              text.count(BUILT_BEGIN))
        check("%s script: exactly one %s" % (name, BUILT_END), text.count(BUILT_END) == 1,
              text.count(BUILT_END))


def test_build_keeps_strings_and_refuses_unsafe_sources():
    """The build keeps every string a comment scanner must leave alone, byte for byte. It refuses,
    by name, a `'''` and a trailing backslash in its sources, which it cannot embed safely. Run at
    the empty queue: the page's text does not depend on the log."""
    triple = 'var __q = "' + "'" * 3 + '";\n'
    for name, root, stem, full, empty in _shipped_cases():
        d = _folder(root, stem, empty, ASSET_FILES)
        try:
            tpl = _asset(root, "dashboard_template.html")
            check("%s build: the template has a </body> to hold the apostrophe case" % name,
                  "</body>" in tpl)
            with open(os.path.join(d, "dashboard_template.html"), "w", encoding="utf-8") as f:
                f.write(tpl.replace("</body>", "<p>Don't</p>\n</body>", 1))
            with open(os.path.join(d, "dashboard.js"), "w", encoding="utf-8") as f:
                f.write(_asset(root, "dashboard.js") + TRICKY_JS)
            with open(os.path.join(d, "dashboard.css"), "w", encoding="utf-8") as f:
                f.write(_asset(root, "dashboard.css") + TRICKY_CSS)
            r = _build_result(d)
            check("%s build: sources that hold the tricky text build, exit 0" % name,
                  r.returncode == 0, (r.stderr or r.stdout)[-200:])
            r, html = _publish_folder(d)
            check("%s build: the page publishes" % name, r.returncode == 0 and html != "",
                  (r.stderr or r.stdout)[-200:])
            for want in KEEP:
                check("%s build: %r survives byte for byte" % (name, want), want in html)
            for gone in GONE:
                check("%s build: %r is stripped" % (name, gone), gone not in html)
        finally:
            shutil.rmtree(d, ignore_errors=True)

        for label, file, body, cause in (
                ("triple quote", "dashboard.js", _asset(root, "dashboard.js") + triple, "'''"),
                ("trailing backslash", "dashboard.css",
                 _asset(root, "dashboard.css").rstrip("\n") + "\\", "trailing backslash"),
                ("unclosed script", "dashboard_template.html",
                 _with_unclosed(_asset(root, "dashboard_template.html"), "script"),
                 "a <script> never closes"),
                ("unclosed style", "dashboard_template.html",
                 _with_unclosed(_asset(root, "dashboard_template.html"), "style"),
                 "a <style> never closes")):
            d = _folder(root, stem, empty, ASSET_FILES)
            try:
                with open(os.path.join(d, file), "w", encoding="utf-8") as f:
                    f.write(body)
                script = os.path.join(d, "publish_dashboard.py")
                with open(script, encoding="utf-8") as f:
                    before = f.read()
                r = _build_result(d)
                out = r.stdout + r.stderr
                check("%s build refuses a %s by name: exit non-zero, output names %s and the cause"
                      % (name, label, file), r.returncode != 0 and file in out and cause in out,
                      out[-300:])
                check("%s build: the %s refusal is a named cause, not a traceback" % (name, label),
                      "Traceback" not in out, out[-300:])
                with open(script, encoding="utf-8") as f:
                    check("%s build: the %s refusal leaves publish_dashboard.py byte for byte"
                          % (name, label), f.read() == before)
            finally:
                shutil.rmtree(d, ignore_errors=True)


# The opener an unclosed-tag case puts just before </body>. Nothing closes it.
UNCLOSED_OPENER = {"script": "<script>\nvar __unclosed = 1;\n",
                   "style": "<style>\n.__unclosed{color:red}\n"}


def _with_unclosed(tpl, tag):
    """The shipped template with an unclosed <tag> opener just before </body>."""
    return tpl.replace("</body>", UNCLOSED_OPENER[tag] + "</body>", 1)


def _raised(bp, fn, *args):
    """(kind, text) for fn(*args): ("refusal", the Refusal's text), ("none", "") when it returns, or
    (the exception's class name, its text). Any other exception is a value, so a builder bug reads
    as a FAIL line, never as a traceback."""
    try:
        fn(*args)
    except bp.Refusal as e:
        return "refusal", str(e)
    except Exception as e:
        return type(e).__name__, str(e)
    return "none", ""


def test_unclosed_script_or_style_refuses():
    """The page builder refuses a template whose <script> or <style> never closes, since the strip
    would then swallow the rest of the shell. strip_html raises Refusal, and build_pages raises it
    again, naming dashboard_template.html and the cause. Scope first: the shipped template builds
    with no refusal, and each injected opener sits once with no closing tag after it, so a refusal
    comes from that tag and no other. Both shipped shells are subjects. Their verdict does not depend
    on the queue, so the case runs at the empty queue only."""
    bp = _build_module()
    for name, root, stem, full, empty in _shipped_cases():
        d = _folder(root, stem, empty, ASSET_FILES)
        try:
            keep = bp._sentinels(d)
            kind, text = _raised(bp, bp.build_pages, d)
            check("%s unclosed tag: the shipped template builds with no refusal (scope)" % name,
                  kind == "none", "%s: %s" % (kind, text[-200:]))
            for tag in ("script", "style"):
                opener = UNCLOSED_OPENER[tag]
                body = _with_unclosed(_asset(root, "dashboard_template.html"), tag)
                _, sep, after = body.partition(opener)
                check("%s unclosed %s: the opener sits once in the template (scope)" % (name, tag),
                      sep != "" and body.count(opener) == 1)
                check("%s unclosed %s: no </%s> follows the opener (scope)" % (name, tag, tag),
                      "</%s" % tag not in after.lower())
                kind, text = _raised(bp, bp.strip_html, body, keep)
                check("%s unclosed %s: strip_html raises Refusal" % (name, tag),
                      kind == "refusal", "%s: %s" % (kind, text[-200:]))
                with open(os.path.join(d, "dashboard_template.html"), "w", encoding="utf-8") as f:
                    f.write(body)
                kind, text = _raised(bp, bp.build_pages, d)
                check("%s unclosed %s: build_pages raises Refusal" % (name, tag),
                      kind == "refusal", "%s: %s" % (kind, text[-200:]))
                check("%s unclosed %s: the build_pages refusal names dashboard_template.html"
                      % (name, tag), "dashboard_template.html" in text, text[-200:])
                check("%s unclosed %s: the build_pages refusal names the cause, a <%s> never closes"
                      % (name, tag, tag), "a <%s> never closes" % tag in text, text[-200:])
        finally:
            shutil.rmtree(d, ignore_errors=True)


def test_shipped_script_fits_one_read():
    """The shipped publish script stays under 2,000 lines, and each line under 2,000 characters, so
    one default file read holds all of it. The section scope is checked first. The old script is
    already short, so its line limits hold there; the claim's red comes from the post-build mutants."""
    for name, root, *_ in _shipped_cases():
        text = _asset(root, "publish_dashboard.py")
        check("%s script: carries its built section" % name, _section(text) is not None)
        lines = text.split("\n")
        check("%s script: under 2,000 lines" % name, len(lines) < 2000, "%d lines" % len(lines))
        check("%s script: no line over 2,000 characters" % name,
              max(len(l) for l in lines) < 2000, "longest %d" % max(len(l) for l in lines))


def _step0_parts(path):
    """(Step 0 text, its fenced commands, the prose around them) of a SKILL.md."""
    txt = open(path, encoding="utf-8").read()
    step0 = txt.split("## Step 0")[1].split("## Step 1")[0] if "## Step 0" in txt else ""
    code = "\n".join(re.findall(r"```[a-z]*\n(.*?)```", step0, re.S))
    prose = re.sub(r"```[a-z]*\n.*?```", "", step0, flags=re.S)
    return step0, code, prose


def test_step0_copies_one_file():
    """Step 0 copies and compares one file, publish_dashboard.py, because the script is the whole run.
    The three files an older version left behind are named as such. No Step 0 command reads, copies
    or deletes them: nothing reads them, and nothing deletes them (D52, D72)."""
    for name, root in (("netsuite", NS), ("procore", PC)):
        step0, code, prose = _step0_parts(os.path.join(root, "SKILL.md"))
        check("%s Step 0: the section is there" % name, bool(step0))
        lines = code.splitlines()
        cps = [l for l in lines if re.match(r"\s*cp\s", l)]
        cmps = [l for l in lines if re.match(r"\s*cmp\s", l)]
        check("%s Step 0: one cp, and it copies publish_dashboard.py" % name,
              len(cps) == 1 and "publish_dashboard.py" in cps[0], "%d cp line(s)" % len(cps))
        check("%s Step 0: one cmp, and it compares publish_dashboard.py" % name,
              len(cmps) == 1 and "publish_dashboard.py" in cmps[0], "%d cmp line(s)" % len(cmps))
        named = [f for f in OLD_CODE_FILES if f in code]
        check("%s Step 0: no command reads, copies or deletes an old file" % name,
              not named, named)
        check("%s Step 0: no read-back of the layout marker" % name,
              "layout template" not in code, "layout template in a command")
        missing = [f for f in OLD_CODE_FILES if f not in prose]
        check("%s Step 0: names each old file in its prose" % name, not missing, missing)
        check("%s Step 0: says an older version left the old files" % name,
              re.search(r"\bolder\b", prose) is not None)
        check("%s Step 0: says nothing reads them and nothing deletes them" % name,
              re.search(r"nothing\s+reads", prose) is not None
              and re.search(r"nothing\s+deletes", prose) is not None)


def test_generated_section_holds_no_shared_marker():
    """No `SHARED:` text sits inside the generated section, and the page the script publishes
    carries none. The section check runs only once the section is present, so it has a subject."""
    for name, root, stem, full, empty in _shipped_cases():
        sec = _section(_asset(root, "publish_dashboard.py"))
        check("%s section: present, so the marker check has a subject" % name, sec is not None)
        if sec is not None:
            check("%s section: no SHARED: marker inside it" % name, "SHARED:" not in sec,
                  sec[sec.find("SHARED:") - 40:sec.find("SHARED:") + 40])
        r, html = _publish_page(root, stem, empty, flags=())
        check("%s section: the published page carries no SHARED: marker" % name,
              r.returncode == 0 and "SHARED:" not in html, (r.stderr or r.stdout)[-200:])


def test_step0_write_states():
    """A run declared that state would not persist because the workspace folder was
    OneDrive-synced, and went session-local without ever attempting the write
    (reported 2026-08-27). Every phrase in that message came from Step 0, which
    described the fallback without ever saying the failure has to be observed - and
    helpfully listed plausible causes a run can match against in advance. Same bug
    class as `empty` vs `failed` and `scanned` vs `unsupported`: two states collapsed,
    so the one that means "nobody looked" reports as the one that means "it failed".

    The rule that would have caught it existed only in CLAUDE.md, which the running
    skill never reads. These assertions live here so it cannot quietly leave the
    prompt again."""
    for label, root in (("netsuite", NS), ("procore", PC)):
        txt = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
        step0 = txt.split("## Step 0")[1].split("## Step 1")[0] if "## Step 0" in txt else ""
        check("%s: Step 0 is where the workspace write is specified" % label, bool(step0))

        # The three outcomes, each named. `not attempted` is the one that was missing.
        for state in ("kept", "refused", "not attempted"):
            check("%s: Step 0 names the `%s` outcome" % (label, state),
                  "`%s`" % state in step0)
        check("%s: the fallback is tied to `refused`, not to a failure in general" % label,
              "belongs to `refused` alone" in step0)

        # A write is proven by reading it back, not by having issued it.
        check("%s: the write is confirmed by reading it back" % label,
              "read it back" in step0)

        # The actual defect: reasoning from a property of the folder to a refused write.
        check("%s: inferring the outcome from the folder is forbidden" % label,
              "never infer the outcome from a property of" in step0)
        check("%s: the OneDrive reasoning is named as wrong, not left implicit" % label,
              "OneDrive" in step0)

        # "State will not persist" with no error named is the `unreadable` defect again.
        check("%s: a genuine fallback has to name what refused it" % label,
              "name what refused it" in step0)

        # A run left a 6 KB `log.gz.b64` in the workspace folder and could not delete it
        # (reported 2026-08-28) - the second improvisation into this gap after `_to_delete/`.
        # Both times the rule was present and listed *mechanisms* ("no temp file, no
        # write-then-move"), which a transfer encoding does not obviously match. The property
        # is what has to be stated, so these assert the property rather than the list.
        check("%s: the folder's permitted contents are an allowlist, not a list of bad habits"
              % label, "the only files that may exist in this folder" in step0)
        check("%s: staging a file to move bytes in or out is forbidden by name" % label,
              "never stage a file to move bytes into or out of this folder" in step0)
        check("%s: re-encoded copies are named, since that is the form it took" % label,
              all(w in step0 for w in ("base64-encoded", "chunked")))
        check("%s: the alternative is stated, not just the prohibition" % label,
              "Write the destination file itself" in step0)
        check("%s: an impossible write is `refused`, never a workaround that leaves a stray"
              % label, "not a workaround that leaves something behind" in step0)


def test_login_states():
    """A run reached the Procore sign-in screen, cited a "hard constraint" that appears
    nowhere in SKILL.md, reviewed nothing, and reported that the next scheduled window
    would retry (reported 2026-09-10). Two defects, both in the prose rather than in the
    behaviour.

    The rung had stated the sheet's never-types-your-password promise as a bolded absolute
    and demoted the permitted email-plus-Continue step to a subordinate clause underneath
    it, so the narrow permission became unreachable and the refusal was assembled out of
    the skill's own words - the Step 0 shape again, one rung along. And "a hand-off to the
    user, never a retry" named a category without ever saying what the action is, so the
    run improvised the one recovery that cannot work: an expired session does not heal on
    its own, so every window until someone signs in fails identically.

    These assertions live here so neither half can quietly leave the prompt again."""
    txt = open(os.path.join(PC, "SKILL.md"), encoding="utf-8").read()
    # The authentication rung sits in Step 0, alongside first-run setup - not in Step 1,
    # which builds the queue once a session already exists.
    step1 = txt.split("## Step 0")[1].split("## Step 1")[0] if "## Step 0" in txt else ""
    check("procore: Step 0 is where authentication is specified", bool(step1))

    # The three outcomes, each named. `email-only` is the one that became unreachable.
    for state in ("authenticated", "email-only", "wall"):
        check("procore: Step 0 names the `%s` outcome" % state, "`%s`" % state in step1)

    # The email step is a permission, not an exception grudgingly carved out of a ban.
    check("procore: the email step is stated as permitted",
          "This step is permitted, not an exception" in step1)
    # A password box makes it a `wall` even when an email field sits beside it - the run
    # that failed described the screen as an "email/password form".
    check("procore: a password box decides `wall` regardless of an email field",
          "whether or not an email field sits beside it" in step1)

    # The hand-off has to be an action with a stated shape, not a category.
    check("procore: a hand-off is named as an action, not the end of the run",
          "A hand-off is an action, not the end of the run" in step1)
    check("procore: the unwatched case is answered rather than left to improvisation",
          "a scheduled window" in step1)

    # The recovery the run invented, forbidden by name.
    check("procore: claiming a later window will retry is forbidden",
          "never report that a later window will retry" in step1)
    check("procore: and the reason is stated, not just the prohibition",
          "does not heal on its own" in step1)

    # The misreading itself, named in the file the run actually reads.
    check("procore: the sheet's promise is scoped to the password",
          "never types your password" in step1)
    check("procore: the defect is recorded where the running skill can see it",
          "hard constraint" in step1)

    # The email step named no value, so a run weighed the session email against its own
    # privacy rule and handed off (reported 2026-10-06). The value is the user's stored answer.
    check("procore: the email step types the stored `config.loginEmail`",
          "`config.loginEmail`" in step1)


# ------------------------------------------------ 17. NetSuite multi-file carry
def test_netsuite_multifile_carry():
    """A bill with an invoice plus a backup schedule saw the schedule as new on every
    run, because the old rule tested only the single `attachmentFile` for "new
    attachment" - so a second file that was always there never stopped looking new,
    and the carry never applied to a multi-file bill (reported by the maintainer).

    The first fix defined `attachmentFiles` as "every attached file THIS RUN opened" -
    which a carry run opens none of, so the field would go empty and break the carry
    on the very next run. Fixed to "opened by the review that set this verdict", the
    same phrasing Procore already uses for its own whole-entry carry, and the clear
    bullet now says explicitly that the whole entry, `attachmentFiles` included, is
    carried untouched.

    This is also where the bandaid lives, named rather than hidden: connector mode
    only ever sees the one named-field file, so a new *unnamed* file on a connector-
    mode bill still is not detected. Browser mode's `media.nl` DOM read sees every
    attachment. Building a connector query to list every file is out of scope here;
    the gap is recorded as a gap, not silently left implied by the prose.
    """
    txt = open(os.path.join(NS, "SKILL.md"), encoding="utf-8").read()
    on_each_run = txt.split("On each run:")[1].split("## Step 7")[0] if \
        "On each run:" in txt else ""
    check("netsuite: On each run is where the carry rule sits", bool(on_each_run))

    check("netsuite: attachmentFiles is a documented log field", "attachmentFiles" in txt)
    check("netsuite: the field is the verdict-setting review's own opens, not this run's",
          "every attached file the review that set this verdict opened" in txt)
    check("netsuite: the new-attachment test compares file ids, not the single "
          "attachmentFile", "Compare NetSuite file ids, not names" in on_each_run)
    check("netsuite: the test is against the whole attachmentFiles list",
          "absent from the last review's `attachmentFiles`" in on_each_run)
    check("netsuite: a whole-entry carry keeps attachmentFiles untouched, not reset",
          "The whole entry, `attachmentFiles` included, is carried untouched" in on_each_run)
    check("netsuite: the connector-mode limit is named, not left implicit",
          "In connector mode only the named-field files are visible" in on_each_run)


# ------------------------------------------------------- 8. PO identity rules
def test_dashboard_view():
    """The toolbar had no coverage at all, and the default sort is the one setting every
    reader lands on without choosing it. Three things are guarded here, each of which has
    already failed once in some form: a default that cannot reach an existing user, a
    comparator that is not a valid comparator, and a sticky rule with no room to travel."""
    for label, root, key, oldkey in (("netsuite", NS, "ns_view_v2", "ns_view_v1"),
                                     ("procore",  PC, "pc_view_v3", "pc_view_v2")):
        shell = _asset(root, "dashboard_template.html")
        css = _asset(root, "dashboard.css")
        js = _asset(root, "dashboard.js")
        page = _page_src(root)

        m = re.search(r"var DEFV=\{sort:\"(\w+)\"", js)
        check("%s: default sort is newest" % label, bool(m) and m.group(1) == "newest",
              "found %s" % (m.group(1) if m else "no DEFV"))

        # A new default that ships under the old storage key reaches nobody who has ever
        # touched the toolbar - their stored view simply overrides it, for good.
        check("%s: view key was bumped with the default" % label, 'VKEY="%s"' % key in js)
        check("%s: the previous view key is migrated, not dropped" % label,
              'OLDVKEY="%s"' % oldkey in js and "delete sv.sort" in js)

        # Returning 1 for both orderings when both dates are absent is not a valid
        # comparator; an engine may produce any order from it.
        check("%s: the date comparator handles both-null" % label,
              "if(ad==null&&bd==null)return 0;" in js)

        # retired: see branch archive/actionable-retired, actionable-retired/scripts/test_skill_code.cut.py, review-only-mode
        # Execute mode is gone, so no part of the page may carry a decision control or the
        # batched bar those controls fed. review-only-mode, execute mode retired.
        check("%s: no per-item mark control survives" % label,
              'onclick="mark(' not in page, "found onclick=\"mark(")
        check("%s: no execute bar survives" % label,
              'id="bar"' not in page, 'found id="bar"')

        # ---- the floating header ------------------------------------------------------
        # The frame is sized to its own content and the HOST scrolls, so nothing in CSS can
        # pin anything: measured in Chromium, window.innerHeight === document.scrollHeight
        # and window.scrollY stays 0. #floathdr is therefore placed from JavaScript against
        # a band read through IntersectionObserver, whose intersectionRect is clipped by
        # ancestor viewports across the cross-origin boundary. These assertions pin the
        # mechanism; the positions themselves need a browser (scripts/measure_float.js).
        check("%s: the floating header and its sentinel are in the markup" % label,
              'id="floathdr"' in shell and 'id="bandsen"' in shell)
        check("%s: the floating header has a containing block to be placed in" % label,
              ".wrap{position:relative}" in css and "#floathdr{position:absolute" in css)
        m_float = re.search(r"#floathdr\{[^}]*\}", css)
        check("%s: the floating header is NOT sticky - it has nowhere to travel" % label,
              bool(m_float) and "sticky" not in m_float.group(0) and "fixed" not in m_float.group(0))

        # A scroll listener is the obvious-looking way to do this and it is dead code here:
        # this document never scrolls, so the event never fires and the bar never moves.
        check("%s: the band is not tracked by a scroll event" % label,
              'addEventListener("scroll"' not in page and "onscroll" not in page)

        # One full-height sentinel is the trap. Thresholds are ratios, so a 700px viewport
        # over a 4,000px sentinel stays at 17% however far you scroll and no threshold is
        # ever crossed - observed at 4 callbacks for a whole page, with a stale band at
        # three of six offsets. Contiguous tiles are what make the top edge readable.
        check("%s: the sentinel is a tiled column, not one full-height element" % label,
              "BAND_TILE" in js and "bandBuild" in js and "sen.appendChild(t)" in js)
        check("%s: the observer gets a threshold list, not a single ratio" % label,
              "for(var i=0;i<=20;i++)th.push(i/20)" in js and "{threshold:th}" in js)

        # Filtering the queue changes the page height. Tiles that stopped short of the new
        # bottom read as "off screen" down there, and the bar would vanish mid-queue.
        check("%s: re-tiling is wired to the page's height, not to a render path" % label,
              "new ResizeObserver(function(){bandBuild()}).observe(" in js)

        # The bar duplicates controls that are already in the page, so it is out of the tab
        # order and hidden from screen readers rather than announced twice.
        check("%s: the floating bar is a visual duplicate only" % label,
              'id="floathdr" aria-hidden="true"' in shell and 'tabindex="-1"' in js)


def test_po_identity_rules():
    """A bill's PO must come from the transaction linkage, never from the typed
    `custbody3` reference. Reading the typed field as the coding produced
    confident, false "coded to the wrong PO" flags on correctly coded bills
    (observed 2026-08-20 on five of five bills). These assertions guard the
    specific queries whose absence caused it - if someone reverts the SQL, this
    goes red rather than the next reviewer's queue going wrong."""
    src = open(os.path.join(NS, "SKILL.md"), encoding="utf-8").read()
    # Prose in this file gets re-wrapped, so match sentences against a
    # whitespace-flattened copy. A rewrap must not silently retire a guard.
    flat = re.sub(r"\s+", " ", src)

    sql = re.findall(r"```sql\n(.*?)```", src, re.S)
    link_q = [q for q in sql if "previoustransactionlinelink" in q]
    check("po: the linkage table is queried", len(link_q) >= 2,
          "found %d queries using it" % len(link_q))
    check("po: EVERY linkage query filters to the order-to-bill link",
          bool(link_q) and all("linktype = 'OrdBill'" in q for q in link_q),
          "%d of %d filter" % (sum("linktype = 'OrdBill'" in q for q in link_q), len(link_q)))
    check("po: ShipRcpt double-counting is called out", "ShipRcpt" in src)
    check("po: the per-line-pair fan-out is warned about",
          "one row per line pair" in flat)
    check("po: aggregates are deduplicated to distinct bills",
          "SELECT DISTINCT" in src and "distinct bill ids" in flat)

    check("po: the typed field is aliased as typed, not as the ref",
          "custbody3 AS po_typed" in src and "custbody3 AS po_ref" not in src)
    check("po: the PO pull keys on the linkage id, not a document-number string",
          "WHERE t.id IN (<po_id" in src and "WHERE t.tranid IN ('PO____')" not in src)

    for state in ("linked", "unlinked", "failed"):
        check("po: state %r is named" % state, "`%s`" % state in src)
    check("po: the three states are not collapsible",
          "Never collapse these three" in flat)

    check("po: a typed mismatch is a data-entry note, not a misallocation",
          "data-entry note" in flat)
    check("po: a typed mismatch never flags an item on its own",
          "never makes an item `flagged` on its own" in flat)
    check("po: a zero billed-to-date is not a finding",
          "A zero is not a finding" in flat)
    check("po: billed-to-date and pending are kept apart",
          "Do not fold pending into billed-to-date" in flat)
    check("po: the memo-derived poContext route is retired",
          "Never derive a `poContext` figure from a vendor-plus-memo search" in flat)


# ----------------------------------------------------------- 9. NetSuite poLine
def test_po_line():
    """The dashboard must keep the three PO states distinct. Rendering an
    `unlinked` or `failed` PO the same way as a `linked` one would present an
    unconfirmed PO as confirmed - the same misfile the skill just removed."""
    js = _asset(NS, "dashboard.js")
    m = re.search(r"(function poLine\(it\)\{.*?\n\})", js, re.S)
    if not m:
        sys.exit("ABORT: poLine() not found in the NetSuite dashboard template. This "
                 "test extracts it from the template on purpose - if it moved, fix "
                 "this test rather than duplicating the function.")
    script = ("function esc(s){return String(s==null?'':s)}\n" + m.group(1) + """
var out = {
  linked:   poLine({poRef:"PO16093", poLink:"linked"}),
  unlinked: poLine({poRef:"PO16093", poLink:"unlinked"}),
  failed:   poLine({poRef:"PO16093", poLink:"failed"}),
  empty:    poLine({})
};
console.log(JSON.stringify(out));
""")
    code, out, err = run_node(script)
    if code != 0:
        check("poLine runs", False, (err.splitlines() or ["non-zero exit"])[0])
        return
    r = json.loads(out)
    warn = "var(--warn-fg)"
    check("poLine: linked names the applied PO", "PO16093" in r["linked"] and "Applied to" in r["linked"])
    check("poLine: linked is not warn-coloured", warn not in r["linked"])
    check("poLine: unlinked says no PO is applied", "No PO applied" in r["unlinked"])
    check("poLine: unlinked is visibly unconfirmed", warn in r["unlinked"])
    check("poLine: unlinked still names what the record claims", "PO16093" in r["unlinked"])
    check("poLine: failed says the linkage was not read", "could not be read" in r["failed"])
    check("poLine: failed is NOT rendered as unlinked",
          "No PO applied" not in r["failed"] and warn in r["failed"])
    check("poLine: the three states are mutually distinct",
          len({r["linked"], r["unlinked"], r["failed"]}) == 3)
    check("poLine: an older payload renders nothing rather than guessing", r["empty"] == "")


# ------------------------------------------- 12. custom tool subtypes (`icr`)
def test_custom_tool_subtype():
    """A GenericToolItem's record link and cost fields come from its own custom tool.

    One queue carried two custom tools - Internal Change Risk and Customer Change Request,
    the second one 37 of 62 items - and the config had only ever been told about one. Every
    one of those 37 got a link built with the other tool's id, which resolves to a real page
    in the wrong tool rather than 404ing, and cost fields read through a mapping that does not
    describe them. Fail closed on both: no link rather than a wrong one, and an item whose
    cost checks could not run is not `clear`.
    """
    d = tempfile.mkdtemp()
    try:
        _copy_assets(PC, d)
        base = {"projectId": "9", "kind": "icr", "project": "A - B", "counterparty": "X",
                "amount": 1000, "step": "Cost Gate", "responses": ["Yes", "Reject"],
                "verdict": "clear", "head": "h", "facts": ["f"], "detail": "d"}
        cfg = {"company": "0", "customTools": {
            "Internal Change Risk (88)": {"toolId": "88", "costFields": {
                "vendorProposed": "custom_field_1", "compassAccepted": "custom_field_2"}},
            "Customer Change Request (77)": {"toolId": "77", "costFields": {
                "romCost": "custom_field_3"}}}}
        log = {"lastCompletedRun": "2026-09-01", "lastRunTime": "2026-09-01 09:00",
               "suppressed": 0, "config": cfg, "items": {
                   "icr": dict(base, itemId="111", docNo="#ICR-1",
                               subtype="Internal Change Risk (88)"),
                   "ccr": dict(base, itemId="222", docNo="#CCR-1",
                               subtype="Customer Change Request (77)"),
                   "unmapped": dict(base, itemId="333", docNo="#NEW-1",
                                    subtype="Some Other Tool (99)"),
                   "nosubtype": dict(base, itemId="444", docNo="#OLD-1", verdict="flagged"),
                   "unmapped_tied": dict(base, itemId="555", docNo="#NEW-2",
                                    subtype="Some Other Tool (99)", verdict="tied")}}
        json.dump(log, open(os.path.join(d, "_procore_review_log.json"), "w"))
        out_html = os.path.join(d, "index.html")
        r = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py"),
                            out_html], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            check("publish script runs (subtypes)", False,
                  (r.stderr or r.stdout).strip().splitlines()[-1:] or "")
            return
        blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/",
                         open(out_html, encoding="utf-8").read(), re.S).group(1)
        items = {i["doc"]: i for i in json.loads(blob)["items"]}
        check("subtype: each tool keeps its own tool id",
              items["#ICR-1"]["toolId"] == "88" and items["#CCR-1"]["toolId"] == "77",
              "%s / %s" % (items["#ICR-1"]["toolId"], items["#CCR-1"]["toolId"]))
        check("subtype: an unmapped subtype gets no tool id rather than another tool's",
              items["#NEW-1"]["toolId"] == "", items["#NEW-1"]["toolId"])
        check("subtype: an unmapped subtype cannot stay clear",
              items["#NEW-1"]["verdict"] == "skipped", items["#NEW-1"]["verdict"])
        # Re-pointed (was: it keeps its response buttons, D78, now in the execute-rules-retired record). Review-only plugins (D91)
        # retired the buttons; skipped rows are compact with no resp (ruling 2026-10-07).
        check("subtype: an unmapped subtype is a compact skipped row - no resp key",
              items["#NEW-1"]["verdict"] == "skipped" and items["#NEW-1"]["toolId"] == ""
              and "resp" not in items["#NEW-1"], sorted(items["#NEW-1"]))
        check("subtype: an unmapped subtype demotes a tied item too",
              items["#NEW-2"]["verdict"] == "skipped", items["#NEW-2"]["verdict"])
        check("subtype: an item with no subtype recorded is not guessed either",
              items["#OLD-1"]["toolId"] == "")
        check("subtype: a flagged item stays flagged - a flag found is still a flag",
              items["#OLD-1"]["verdict"] == "flagged", items["#OLD-1"]["verdict"])
        check("subtype: the demotion is announced, not silent",
              "Some Other Tool (99)" in (r.stdout + r.stderr))

        # A config predating customTools describes exactly one tool, and must keep working.
        log["config"] = {"company": "0", "icrToolId": "88"}
        json.dump(log, open(os.path.join(d, "_procore_review_log.json"), "w"))
        r2 = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py"),
                             out_html], capture_output=True, text=True, timeout=60)
        blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/",
                         open(out_html, encoding="utf-8").read(), re.S).group(1)
        items = {i["doc"]: i for i in json.loads(blob)["items"]}
        check("subtype: a pre-customTools config still links every row",
              r2.returncode == 0 and all(items[k]["toolId"] == "88" for k in items),
              {k: items[k]["toolId"] for k in items})

        # The published page must read the item's tool id, not only the config-level floor. The
        # code is read from the page itself, the bytes a reader gets.
        js = open(out_html, encoding="utf-8").read()
        rec = js[js.index("function recUrl"):]
        rec = rec[:rec.index("\n}")]
        check("subtype: recUrl prefers the item's own tool id", "it.toolId" in rec)
        check("subtype: recUrl returns no link rather than a wrong one",
              "if(!tid) return " in rec)
    finally:
        shutil.rmtree(d, ignore_errors=True)


# --------------------------------------------------- 15. the `tied` verdict
def test_tied_verdict():
    """`tied` is the fifth verdict: support was read and a headline figure ties, with
    exactly one named field blank in Procore. It renders like `clear` and `flagged` -
    full detail and its own response verbs - and must not be stripped to the compact
    row that `skipped` gets.
    """
    d = tempfile.mkdtemp()
    try:
        _copy_assets(PC, d)
        log = {
            "lastCompletedRun": "2026-09-23", "lastRunTime": "2026-09-23 09:00",
            "suppressed": 0, "config": {"company": "0", "icrToolId": "0"},
            "items": {
                "tied": {"itemId": "555", "projectId": "9", "commitmentId": "8",
                         "kind": "icr", "type": "Internal Change Risk", "docNo": "#ICR-9",
                         "project": "A - B", "counterparty": "X", "amount": 5000,
                         "step": "Cost Gate", "responses": ["Yes", "Reject"],
                         "verdict": "tied", "head": "h", "facts": ["f"], "detail": "d",
                         "supportRead": ["proposal.pdf"]},
            },
        }
        json.dump(log, open(os.path.join(d, "_procore_review_log.json"), "w"))
        out_html = os.path.join(d, "index.html")
        r = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py"),
                            out_html], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            check("tied: publish script runs", False,
                  (r.stderr or r.stdout).strip().splitlines()[-1:] or "")
            return
        blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/",
                         open(out_html, encoding="utf-8").read(), re.S).group(1)
        items = {i["doc"]: i for i in json.loads(blob)["items"]}
        check("tied: survives publish and lands in index.html",
              "#ICR-9" in items and items["#ICR-9"]["verdict"] == "tied",
              items.get("#ICR-9", {}).get("verdict"))

        # Re-pointed (was: tied not folded in widget.html). The slim widget.html build is
        # deleted (owner ruling 2026-10-07), so the claim now is: no widget.html, and the
        # tied row keeps its verbs and full detail in index.html.
        check("tied: publish writes no widget.html (slim build deleted)",
              not os.path.exists(os.path.join(d, "widget.html")))
        check("tied: keeps its response verbs in index.html",
              items["#ICR-9"].get("resp") == ["Yes", "Reject"], items["#ICR-9"].get("resp"))
        check("tied: keeps full detail in index.html",
              items["#ICR-9"].get("detail") == "d", items["#ICR-9"].get("detail"))
    finally:
        shutil.rmtree(d, ignore_errors=True)


# --------------------------------------------- 15b. the `vendor-tied` verdict
# Owner ruling 2026-10-07: a sixth Procore verdict, ranked below `tied` and above `skipped`.
# Accepted cost blank AND Cost Impact blank, Vendor Proposed ties verbatim to the proposal
# total. Template, VERDICTS and SKILL.md change together (D63, gate verdicts against publish).
def _clock_js(now):
    """A harness prelude that pins the page's clock: `new Date()` and Date.now() return the instant
    `now` (year, month, day, hour), read as UTC, and the zone is UTC. A day count then never reads
    the real date or the machine's offset (P5)."""
    y, mo, d, h = now
    return ("process.env.TZ = 'UTC';\n"
            "var __RealDate = Date, __FIXED = __RealDate.UTC(%d, %d, %d, %d);\n"
            "Date = function () { if (!arguments.length) return new __RealDate(__FIXED);\n"
            "  return new (Function.prototype.bind.apply(__RealDate, [null].concat([].slice.call(arguments))))(); };\n"
            "Date.now = function () { return __FIXED; };\n"
            "Date.UTC = __RealDate.UTC; Date.parse = __RealDate.parse; Date.prototype = __RealDate.prototype;\n"
            % (y, mo - 1, d, h))


def _render_page(index_html, view_sort=None, now=None):
    """Run the published page's own render() in node against a stub DOM. Returns
    ({element id: innerHTML}, [wrapper ids in markup order]). `view_sort` stores that sort in
    the page's saved view (NetSuite's `ns_view_v2`), so a test can pick the verdict sort. `now`,
    a (year, month, day, hour) tuple, pins the page's clock (see _clock_js)."""
    text = open(index_html, encoding="utf-8").read()
    # The page's scripts are the guard, the data block and the code. The code reads REVIEW from
    # the data block, so the two run together, in that order. The guard is not needed to render.
    scripts = re.findall(r"<script>(.*?)</script>", text, re.S)
    data = [s for s in scripts if "/*__REVIEW_DATA__*/" in s][-1]
    # Scope first: the page's code is its last inline script. On a page whose assets are CDN tags
    # that script is the data block, so the render would run no code and prove nothing.
    if "/*__REVIEW_DATA__*/" in scripts[-1]:
        sys.exit("ABORT: %s carries no inline code (its assets are CDN tags). Publish it with "
                 "--inline before rendering it." % index_html)
    script = data + "\n" + scripts[-1]
    order = re.findall(r'<div id="(rows|\w+wrap)"', text)
    stored = "null" if view_sort is None else json.dumps(json.dumps({"sort": view_sort}))
    ls_line = ("var localStorage = {getItem(k){return k===\"ns_view_v2\"?" + stored +
               ":null}, setItem(){}};\n")
    harness = """
var out = {};
function el(id){ var e = {style:{}, classList:{add(){},remove(){},toggle(){}}, value:"", options:[],
  children:[], parentNode:null, textContent:"", className:"", scrollHeight:0, clientHeight:0,
  appendChild(){}, insertBefore(){}, removeChild(){}, setAttribute(){}, focus(){}, select(){},
  setSelectionRange(){}, addEventListener(){}, querySelector(){return el("q")},
  querySelectorAll(){return []}, getBoundingClientRect(){return {top:0,height:0}}};
  Object.defineProperty(e, "innerHTML", {get(){return out[id]||""}, set(v){out[id]=v}});
  return e; }
var cache = {};
var document = {getElementById(id){return cache[id]||(cache[id]=el(id))}, body: el("body"),
  documentElement: el("html"),
  addEventListener(){}, querySelector(){return el("q")}, querySelectorAll(){return []},
  createElement(){return el("c")}};
var window = {}; var setInterval = function(){return 0}; var setTimeout = function(){return 0};
// The code's last line probes --dash-css on the stylesheet; the stub answers that it is applied.
var getComputedStyle = function(){ return {getPropertyValue(){ return "1"; }}; };
""" + ls_line + script + """
console.log(JSON.stringify(out));
"""
    if now is not None:
        harness = _clock_js(now) + harness
    rc, o, err = run_node(harness)
    if rc != 0:
        sys.exit("ABORT: page render failed: %s" % (err or o))
    return json.loads(o.splitlines()[-1]), order


def _items_of(path):
    return {i["doc"]: i for i in json.loads(
        re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/",
                  open(path, encoding="utf-8").read(), re.S).group(1))["items"]}


def test_vendor_tied_verdict():
    d = tempfile.mkdtemp()
    try:
        r, out = _publish_log(d, {
            "vt": _base(itemId="601", docNo="#VT", verdict="vendor-tied", head="vh",
                        facts=["vf"], detail="vd", context="vpo", warning="vw"),
            "tie": _base(itemId="602", docNo="#TIE", verdict="tied"),
            "skp": _base(itemId="603", docNo="#SKP", verdict="skipped"),
            "clr": _base(itemId="604", docNo="#CLR")})
        log = r.stdout + r.stderr
        # 1. accepted by publish, counted in the headline between tie out and skipped
        check("vendor-tied: publish accepts the verdict (no abort as unknown)",
              r.returncode == 0, log.strip()[-200:])
        if r.returncode != 0:
            return
        check("vendor-tied: headline counts it between tie out and skipped",
              re.search(r"1 tie out · 1 vendor[- ]tied · 1 skipped", log) is not None, log)
        # 2. full row fields, not compacted like skipped
        it = _items_of(out)["#VT"]
        check("vendor-tied: verdict survives publish", it["verdict"] == "vendor-tied",
              it["verdict"])
        check("vendor-tied: keeps facts, detail, po and poWarn (not a compact row)",
              (it.get("facts"), it.get("detail"), it.get("po"), it.get("poWarn"))
              == (["vf"], "vd", "vpo", "vw"), sorted(it))
        # 3. rendered page: own section after tied, before skipped; not Clear
        secs, order = _render_page(out)
        host = [k for k, v in secs.items() if "#VT" in v]
        check("vendor-tied (--inline page): its row renders in exactly one section, not the clear list",
              len(host) == 1 and host[0] not in ("rows", "tiedwrap", "skipwrap"), host)
        if len(host) == 1:
            h = host[0]
            check("vendor-tied: section sits after tied and before skipped",
                  h in order and "tiedwrap" in order and "skipwrap" in order
                  and order.index("tiedwrap") < order.index(h) < order.index("skipwrap"),
                  order)
            check("vendor-tied: row is not rendered as Clear (G10 final-else trap)",
                  "vclear" not in secs[h], secs[h][:200])
        check("vendor-tied (--inline page): the tiles carry its own counter",
              re.search(r"vendor[- ]tied", secs.get("cards", ""), re.I) is not None,
              secs.get("cards", "")[:300])
        # 4a. an unmapped subtype demotes it to skipped, as for clear and tied
        json.dump({"lastCompletedRun": "2026-10-07", "lastRunTime": "2026-10-07 09:00",
                   "suppressed": 0,
                   "config": {"company": "0", "customTools": {
                       "Internal Change Risk (88)": {"toolId": "88", "costFields": {}}}},
                   "items": {"u": _base(itemId="701", docNo="#U", verdict="vendor-tied",
                                        subtype="Some Other Tool (99)"),
                             "m": _base(itemId="702", docNo="#M", verdict="vendor-tied",
                                        subtype="Internal Change Risk (88)")}},
                  open(os.path.join(d, "_procore_review_log.json"), "w"))
        r2 = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py"),
                             out], capture_output=True, text=True, timeout=60)
        if r2.returncode == 0:
            i2 = _items_of(out)
            check("vendor-tied: an unmapped subtype demotes it to skipped",
                  i2["#U"]["verdict"] == "skipped", i2["#U"]["verdict"])
            check("vendor-tied: a mapped subtype leaves it vendor-tied",
                  i2["#M"]["verdict"] == "vendor-tied", i2["#M"]["verdict"])
        else:
            check("vendor-tied: unmapped-subtype publish runs", False, r2.stderr[-200:])
        # 4b. an unresolved gate makes it ungated
        r3, out3 = _publish_log(d, {
            "cco": _base(itemId="801", docNo="#CCO", kind="cco", wfId="",
                         verdict="vendor-tied"),
            "com": _base(itemId="802", docNo="#COM", kind="com", wfType="",
                         verdict="vendor-tied")})
        if r3.returncode == 0:
            i3 = _items_of(out3)
            check("vendor-tied: a CCO with no wfId becomes ungated",
                  i3["#CCO"]["verdict"] == "ungated", i3["#CCO"]["verdict"])
            check("vendor-tied: a commitment with no wfType becomes ungated",
                  i3["#COM"]["verdict"] == "ungated", i3["#COM"]["verdict"])
        else:
            check("vendor-tied: gate-demotion publish runs", False, r3.stderr[-200:])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_vendor_tied_icr_only():
    """vendor-tied is ICR only: an inv, cco or com item logged with it is demoted to
    skipped by publish, never shown as a vendor-tied row."""
    d = tempfile.mkdtemp()
    try:
        r, out = _publish_log(d, {
            "inv": _base(itemId="901", docNo="#INV", kind="inv", verdict="vendor-tied"),
            "cco": _base(itemId="902", docNo="#CCO", kind="cco", wfId="5",
                         verdict="vendor-tied"),
            "com": _base(itemId="903", docNo="#COM", kind="com",
                         wfType="PurchaseOrderContract", verdict="vendor-tied"),
            "icr": _base(itemId="904", docNo="#ICR", verdict="vendor-tied")})
        check("vendor-tied icr-only: publish runs", r.returncode == 0,
              (r.stderr or r.stdout).strip()[-200:])
        if r.returncode != 0:
            return
        v = {k: i["verdict"] for k, i in _items_of(out).items()}
        for doc in ("#INV", "#CCO", "#COM"):
            check("vendor-tied icr-only: %s is demoted to skipped" % doc,
                  v[doc] == "skipped", v[doc])
        check("vendor-tied icr-only: an ICR keeps it", v["#ICR"] == "vendor-tied", v["#ICR"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_vendor_tied_vocabulary_checks():
    """shared_blocks' verdict checks read verdicts with `[a-z]+`, which cannot match the
    hyphen in `vendor-tied`: a template branch on it is never compared to VERDICTS, and a
    capability-table row naming it is never compared either. Drive both checks on a
    fixture plugin: a branch or row naming `vendor-tied` with the verdict missing from
    VERDICTS must be reported; with it present the checks must be silent."""
    sys.path.insert(0, os.path.join(REPO, "scripts"))
    import shared_blocks as sb
    d = tempfile.mkdtemp()
    old = sb.PLUGINS
    try:
        sk = os.path.join(d, "p", "skills", "s")
        os.makedirs(os.path.join(sk, "assets"))
        pub = os.path.join(sk, "assets", "publish_dashboard.py")
        tpl = os.path.join(sk, "assets", "dashboard_template.html")
        md = os.path.join(sk, "SKILL.md")
        open(pub, "w", encoding="utf-8").write(
            'VERDICTS = ("clear", "flagged", "skipped", "ungated", "tied")\n')
        open(tpl, "w", encoding="utf-8").write(
            '<script>if(it.verdict==="vendor-tied"){}</script>\n')
        open(md, "w", encoding="utf-8").write(
            "| `attachment` | Proposal | `vendor-tied` when Vendor Proposed ties |\n")
        sb.PLUGINS = d
        p1, p2 = sb.check_verdict_vocabulary(), sb.check_capability_verdicts()
        check("vendor-tied: vocabulary check flags a template branch the allowlist lacks",
              any("vendor-tied" in x for x in p1), p1)
        check("vendor-tied: capability check flags a table row the allowlist lacks",
              any("vendor-tied" in x for x in p2), p2)
        open(pub, "w", encoding="utf-8").write(
            'VERDICTS = ("clear", "flagged", "skipped", "ungated", "tied", "vendor-tied")\n')
        p3, p4 = sb.check_verdict_vocabulary(), sb.check_capability_verdicts()
        check("vendor-tied: both checks are silent once the allowlist carries it",
              p3 == [] and p4 == [], (p3, p4))
    finally:
        sb.PLUGINS = old
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------- 15c. the NetSuite `history-open` verdict
# Owner ruling 2026-10-12. Incident: one bill (<BILL-ID>) was flagged although its own figures
# tied (fee table and NetSuite amount), while the approved billing history of its PO (<PO-ID>)
# ran $X,XXX.XX ahead of the vendor's previously-billed figure, unexplained. A third NetSuite
# verdict, ranked between `clear` and `flagged`, with its own row class `vhist`. Template, VERDICTS and SKILL.md change
# together (D63, gate verdicts against publish).
#
# Orders asserted. Rows, under the verdict sort: flagged, history-open, clear (the severity
# rank the ruling names). Summary tiles: Clear, History open, Flagged (the template's own tile
# order, with the new tile between its two neighbours). The default sort is newest, so the row
# test selects the verdict sort through the page's saved view.
#
# Not tested: a total of dollars cleared to approve. NetSuite's template has none; its `In
# queue` tile sums every item, so there is no total for history-open to be excluded from.
_NS_ROW = re.compile(r'<div class="(row[^"]*)" id="row(-?\d+)"')


def _nsrp_item(doc, verdict, **kw):
    b = _nsrp_bill(doc)
    b.update(verdict=verdict, **kw)
    return b


def _ns_rows(rows_html):
    """(row key, row class, row markup) for each rendered row, in DOM order."""
    ms = list(_NS_ROW.finditer(rows_html))
    return [(m.group(2), m.group(1),
             rows_html[m.start():ms[i + 1].start() if i + 1 < len(ms) else len(rows_html)])
            for i, m in enumerate(ms)]


def _render_ns_items(items, view_sort="verdict"):
    """Publish the NetSuite page with no items, so the shipped script inlines the code, then put
    `items` in its data block (the same shape publish writes) and run the page's own code through
    _render_page under the saved sort."""
    rc, out, err, text = _nsrp_publish({})
    if rc != 0:
        check("netsuite render: the shipped script publishes an empty log", False,
              (err or out)[-200:])
        return {}, []
    a = text.index("/*__REVIEW_DATA__*/") + len("/*__REVIEW_DATA__*/")
    b = text.index("/*__END__*/")
    payload = {"lastRun": "2026-10-12 09:00", "lastRunISO": "",
               "config": {"account": "1"}, "items": items}
    text = text[:a] + json.dumps(payload) + text[b:]
    d = tempfile.mkdtemp()
    try:
        page = os.path.join(d, "index.html")
        open(page, "w", encoding="utf-8").write(text)
        return _render_page(page, view_sort=view_sort)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_history_open_verdict():
    items = {
        "701": _nsrp_item("BILL-HIST", "history-open", amount=89,
                          poWarning="Billed $X,XXX.XX ahead of vendor history"),
        "702": _nsrp_item("BILL-FLG", "flagged", amount=200),
        "703": _nsrp_item("BILL-CLR", "clear", amount=300),
    }
    rc, out, err, html = _nsrp_publish(items)
    log = out + err
    check("history-open: publish accepts the verdict (no abort as unknown)", rc == 0,
          log.strip()[-200:])
    # With publish aborted there is no payload: every check below then reads empty and fails.
    blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", html, re.S)
    its = json.loads(blob.group(1))["items"] if blob else []
    by = {i["doc"]: i for i in its}
    check("history-open: headline counts it after flagged, before clear",
          re.search(r"1 flagged · 1 history[ -]open", log) is not None, log[-200:])
    check("history-open: verdict survives publish",
          by.get("BILL-HIST", {}).get("verdict") == "history-open",
          by.get("BILL-HIST", {}).get("verdict"))
    check("history-open: poWarn is kept on the item",
          by.get("BILL-HIST", {}).get("poWarn") == "Billed $X,XXX.XX ahead of vendor history",
          by.get("BILL-HIST", {}).get("poWarn"))
    check("history-open: payload order is flagged, history-open, clear",
          [i["doc"] for i in its] == ["BILL-FLG", "BILL-HIST", "BILL-CLR"],
          [i["doc"] for i in its])

    # The render checks run on the template alone: the same item shape publish writes is
    # injected into the template's data block, so a render defect is not hidden behind a
    # publish abort, and a publish defect is not read as a render defect.
    secs, _ = _render_ns_items([
        {"id": 701, "type": "Bill", "doc": "BILL-HIST", "vendor": "V", "amt": 89,
         "trandate": "8/1/2026", "verdict": "history-open", "head": "h", "facts": ["f"],
         "po": "", "poWarn": "Billed $X,XXX.XX ahead of vendor history", "poRef": "",
         "poLink": "", "detail": "d", "att": ""},
        {"id": 702, "type": "Bill", "doc": "BILL-FLG", "vendor": "V", "amt": 200,
         "trandate": "8/1/2026", "verdict": "flagged", "head": "h", "facts": ["f"],
         "po": "", "poWarn": "", "poRef": "", "poLink": "", "detail": "d", "att": ""},
        {"id": 703, "type": "Bill", "doc": "BILL-CLR", "vendor": "V", "amt": 300,
         "trandate": "8/1/2026", "verdict": "clear", "head": "h", "facts": ["f"],
         "po": "", "poWarn": "", "poRef": "", "poLink": "", "detail": "d", "att": ""}])
    rows = _ns_rows(secs.get("rows", ""))
    cls = {k: c for k, c, _ in rows}
    seg = {k: s for k, _, s in rows}.get("701", "")
    check("history-open: its row carries its own class `vhist`",
          cls.get("701") == "row vhist", cls)
    check("history-open: row is not rendered as Clear or Flagged (final-else trap)",
          ">Clear</span>" not in seg and "vflag" not in seg and "vclear" not in seg, seg[:200])
    check("history-open: verdict sort puts it between flagged and clear",
          [k for k, _, _ in rows] == ["702", "701", "703"], [k for k, _, _ in rows])
    check("history-open: poWarn text stays on its row",
          "Billed $X,XXX.XX ahead of vendor history" in seg and "Worth clearing separately" in seg,
          seg[:300])
    cards = secs.get("cards", "")
    labels = re.findall(r'<div class="l">([^<]*)</div>', cards)
    check("history-open: the tiles carry a History open counter of 1",
          re.search(r'History open</div><div class="v"[^>]*>1<', cards) is not None, cards[:300])
    check("history-open: its tile sits between Clear and Flagged",
          labels[:3] == ["Clear", "History open", "Flagged"], labels)


def test_history_open_needs_warning():
    """Fail closed: a history-open item with no poWarning (empty, or the key absent) is the
    ask-AP warning with nothing behind it, so publish demotes it to flagged and says which
    item it demoted. An item that carries its warning keeps history-open."""
    items = {
        "701": _nsrp_item("BILL-EMPTY", "history-open", amount=89, poWarning=""),
        "702": _nsrp_item("BILL-NOKEY", "history-open", amount=200),
        "703": _nsrp_item("BILL-WARNED", "history-open", amount=300,
                          poWarning="Billed $X,XXX.XX ahead of vendor history"),
    }
    rc, out, err, html = _nsrp_publish(items)
    log = out + err
    check("history-open no-warning: publish runs (demotes, does not abort)", rc == 0,
          log.strip()[-200:])
    blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", html, re.S)
    by = {i["doc"]: i for i in json.loads(blob.group(1))["items"]} if blob else {}
    for doc in ("BILL-EMPTY", "BILL-NOKEY"):
        check("history-open no-warning: %s is demoted to flagged" % doc,
              by.get(doc, {}).get("verdict") == "flagged", by.get(doc, {}).get("verdict"))
        check("history-open no-warning: a WARNING names %s" % doc,
              any("WARNING" in l and doc in l for l in log.splitlines()), log[-200:])
    check("history-open no-warning: a warned item keeps history-open",
          by.get("BILL-WARNED", {}).get("verdict") == "history-open",
          by.get("BILL-WARNED", {}).get("verdict"))


_NS_WARN_CLAMP = re.compile(r"\.pwarn \.([\w-]+)\s*\{[^}]*line-clamp")
_NS_SPAN = r'<span class="([^"]*)" id="pw%s">'


def test_history_open_warning_not_clipped():
    """A history-open row shows its poWarning in full. Detection: the template's own CSS
    decides what clips. A rule `.pwarn .X{...line-clamp...}` names each clamped class; the
    history-open row's warning span must carry none of them, and the row must carry no
    `more` control (the control that reveals clipped text). If the template stops clamping,
    the set is empty and the check holds trivially."""
    long_warn = ("Billed $X,XXX.XX ahead of vendor history, approved across several billing "
                 "cycles with no reconciling note on the PO record, so it runs past three "
                 "lines in the dashboard column.")
    secs, _ = _render_ns_items([
        {"id": 701, "type": "Bill", "doc": "BILL-HIST", "vendor": "V", "amt": 89,
         "trandate": "8/1/2026", "verdict": "history-open", "head": "h", "facts": ["f"],
         "po": "", "poWarn": long_warn, "poRef": "", "poLink": "", "detail": "d", "att": ""}])
    rows = _ns_rows(secs.get("rows", ""))
    seg = {k: s for k, _, s in rows}.get("701", "")
    clamped = set(_NS_WARN_CLAMP.findall(_asset(NS, "dashboard.css")))
    span = re.search(_NS_SPAN % "701", seg)
    span_classes = set(span.group(1).split()) if span else set()
    check("history-open unclipped: the warning text is rendered in full",
          long_warn in seg, seg[:300])
    check("history-open unclipped: its warning span carries no clamped class %s"
          % sorted(clamped), span is not None and not (span_classes & clamped),
          span.group(0) if span else "no span")
    check("history-open unclipped: the row has no `more` control",
          'class="more"' not in seg, seg[-300:])


def test_history_open_vocabulary_checks():
    """shared_blocks' capability check compares table verdicts to a hard-coded tuple, not to
    the publish allowlist, so a capability-table row naming `history-open` is never compared
    to VERDICTS. The template-branch check already reads hyphens. Drive both on a fixture
    plugin: a branch or row naming `history-open` that VERDICTS lacks must be reported; with
    it present, both checks must be silent."""
    sys.path.insert(0, os.path.join(REPO, "scripts"))
    import shared_blocks as sb
    d = tempfile.mkdtemp()
    old = sb.PLUGINS
    try:
        sk = os.path.join(d, "p", "skills", "s")
        os.makedirs(os.path.join(sk, "assets"))
        pub = os.path.join(sk, "assets", "publish_dashboard.py")
        tpl = os.path.join(sk, "assets", "dashboard_template.html")
        md = os.path.join(sk, "SKILL.md")
        open(pub, "w", encoding="utf-8").write(
            'VERDICTS = ("clear", "flagged")\n')
        open(tpl, "w", encoding="utf-8").write(
            '<script>if(it.verdict==="history-open"){}</script>\n')
        open(md, "w", encoding="utf-8").write(
            "| `attachment` | Bill | `history-open` when the billing history runs ahead |\n")
        sb.PLUGINS = d
        p1, p2 = sb.check_verdict_vocabulary(), sb.check_capability_verdicts()
        check("history-open: vocabulary check flags a template branch the allowlist lacks",
              any("history-open" in x for x in p1), p1)
        check("history-open: capability check flags a table row the allowlist lacks",
              any("history-open" in x for x in p2), p2)
        open(pub, "w", encoding="utf-8").write(
            'VERDICTS = ("clear", "history-open", "flagged")\n')
        p3, p4 = sb.check_verdict_vocabulary(), sb.check_capability_verdicts()
        check("history-open: both checks are silent once the allowlist carries it",
              p3 == [] and p4 == [], (p3, p4))
    finally:
        sb.PLUGINS = old
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------------ 16. carried-forward attachments
def test_carried_attachments():
    """`supportCarried` (files read on an earlier run, not reopened this run) must stay a
    field of its own, distinct from `supportRead`, all the way through publish and into
    the template's render. Folding the two together is exactly the defect this field
    exists to avoid: `supportRead` names the files the run that set the verdict opened
    and parsed, and a carried file merged into it would make that no longer true, on the
    very carry the field exists to describe.
    """
    d = tempfile.mkdtemp()
    try:
        _copy_assets(PC, d)
        log = {
            "lastCompletedRun": "2026-09-24", "lastRunTime": "2026-09-24 09:00",
            "suppressed": 0, "config": {"company": "0", "icrToolId": "0"},
            "items": {
                "carried": {"itemId": "777", "projectId": "9", "commitmentId": "8",
                            "kind": "icr", "type": "Internal Change Risk", "docNo": "#ICR-7",
                            "project": "A - B", "counterparty": "X", "amount": 3000,
                            "step": "Cost Gate", "responses": ["Yes", "Reject"],
                            "verdict": "skipped", "head": "h", "facts": ["f"], "detail": "d",
                            "supportRead": ["CCR-20 — new-invoice.pdf"],
                            "supportCarried": ["CCR-11 — proposal.pdf"]},
            },
        }
        json.dump(log, open(os.path.join(d, "_procore_review_log.json"), "w"))
        out_html = os.path.join(d, "index.html")
        r = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py"),
                            out_html], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            check("carried: publish script runs", False,
                  (r.stderr or r.stdout).strip().splitlines()[-1:] or "")
            return
        blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/",
                         open(out_html, encoding="utf-8").read(), re.S).group(1)
        items = {i["doc"]: i for i in json.loads(blob)["items"]}
        it = items["#ICR-7"]
        check("carried: supportRead stays this-run-only",
              it.get("att") == "CCR-20 — new-invoice.pdf", it.get("att"))
        check("carried: supportCarried lands in its own field, not merged into att",
              it.get("carried") == "CCR-11 — proposal.pdf", it.get("carried"))

        # Render the row for real, with the template's own itemRow() and its real
        # helpers - not a grep for the field name in the template's source text, which
        # would stay green even if the label rendered the wrong field's value.
        html = render_item_row(os.path.join(d, "dashboard_template.html"), it)
        check("carried: Show detail reads 'Read: CCR-20 — new-invoice.pdf'",
              "Read: CCR-20 — new-invoice.pdf" in html, html)
        check("carried: the carried label carries the carried value, not supportRead's",
              "Carried forward, not re-read: CCR-11 — proposal.pdf" in html, html)
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------------ 18. verdict render guard
def _publish_verdicts(publish_py):
    """The exact verdicts a publish script accepts, parsed from its own VERDICTS
    constant - never a hand-typed copy, so a verdict added to the allowlist is
    covered here without anyone remembering to update a second list
    (`no-guard-on-render-fallback`, a dropped verdict branch defaulting to clear)."""
    src = open(publish_py, encoding="utf-8").read()
    m = re.search(r"^VERDICTS\s*=\s*(\(.*?\))\s*$", src, re.M)
    if not m:
        sys.exit("ABORT: no VERDICTS constant in %s" % publish_py)
    return ast.literal_eval(m.group(1))


def test_verdict_render_guard():
    """`no-guard-on-render-fallback`: `itemRow()` in each template branches on the
    verdict with an if/else-if chain (Procore) or a ternary (NetSuite) ending in a
    bare `clear` fallback. A reviewer once deleted the `tied` branch and every
    automated check stayed green,
    because the only render test read the JSON payload out of index.html and never
    called itemRow(). This drives the template's real itemRow() for every verdict
    the publish allowlist accepts, and fails if a non-clear verdict's row carries
    clear's row class instead of its own.
    """
    procore_markers = {"flagged": "vflag", "skipped": "vskip", "ungated": "vgate",
                        "tied": "vtied", "vendor-tied": "vvtied", "clear": "vclear"}

    def procore_item(v):
        return {"id": "1", "pid": "9", "cid": "8", "kind": "icr", "wf": "GenericToolItem",
                "toolId": "1", "type": "ICR", "doc": "#D-1", "vendor": "V",
                "projLabel": "P", "amt": 100, "due": None, "step": "S", "resp": [],
                "verdict": v, "head": "h", "facts": ["f"], "po": "", "poWarn": "",
                "detail": "d", "att": "", "carried": ""}

    netsuite_markers = {"flagged": "vflag", "clear": "vclear", "history-open": "vhist"}
    netsuite_fns = ("esc", "money", "recUrl", "parseNsDate", "ageDaysRaw", "ageDays",
                    "poLine", "classify", "itemRow")

    def netsuite_item(v):
        return {"id": "1", "type": "Bill", "doc": "BILL-1", "vendor": "V", "amt": 100,
                "trandate": None, "verdict": v, "head": "h", "facts": ["f"],
                "po": "", "poWarn": "", "detail": "d", "att": "", "poLink": ""}

    cases = [
        ("procore-open-items-review", os.path.join(PC, "assets/publish_dashboard.py"),
         os.path.join(PC, "assets/dashboard_template.html"), procore_markers,
         procore_item, None, None),
        ("netsuite-approval-double-check", os.path.join(NS, "assets/publish_dashboard.py"),
         os.path.join(NS, "assets/dashboard_template.html"), netsuite_markers,
         netsuite_item, netsuite_fns, "classify"),
    ]
    for label, publish_py, tpl_path, markers, make_item, fn_names, second_arg_fn in cases:
        verdicts = _publish_verdicts(publish_py)
        missing = [v for v in verdicts if v not in markers]
        if missing:
            sys.exit("ABORT: %s: no expected row class for verdict(s) %s - this test's "
                      "marker map needs one, read from the template's itemRow()."
                      % (label, missing))
        for v in verdicts:
            item = make_item(v)
            if fn_names:
                call = "itemRow(%s, %s(%s))" % (json.dumps(item), second_arg_fn,
                                                 json.dumps(item))
                html = render_item_row(tpl_path, item, fn_names=fn_names, call=call)
            else:
                html = render_item_row(tpl_path, item)
            own = 'class="row %s"' % markers[v]
            check("%s: verdict %r renders its own row class (%s)" % (label, v, markers[v]),
                  own in html, html[:200])
            if v != "clear":
                clear_marker = 'class="row %s"' % markers["clear"]
                check("%s: verdict %r does not fall back to clear's row class"
                      % (label, v), clear_marker not in html, html[:200])


# ------------------------------------------ 13. a large render survives a read
def test_render_fits_one_read():
    """The rendered dashboard has to be readable before it can be handed to show_widget.

    A widget takes its HTML inline, so rendering means reproducing the file through a tool
    call - which means reading it first. On 2026-09-01 a 62-item Procore queue published to
    2,834 lines, past a default file read, and the run declined to render it. serialise()
    emits one compact line per item for that reason. This pins both axes: the line count a
    default read has to cover, and no single line long enough to be truncated on its own.

    Bounds, not thresholds: they are properties of the read, and the point is that a real
    queue stays well inside them. 62 items is the largest queue observed.
    """
    for name, root, log in (("procore", PC, _big_procore_log()),
                            ("netsuite", NS, _big_netsuite_log())):
        d = tempfile.mkdtemp()
        try:
            _copy_assets(root, d)
            stem = "_procore_review_log.json" if name == "procore" else "_netsuite_review_log.json"
            json.dump(log, open(os.path.join(d, stem), "w"))
            out_html = os.path.join(d, "index.html")
            r = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py"),
                                "--inline", out_html], capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                check("%s: publish script runs (large queue)" % name, False,
                      (r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout)
                      else "non-zero exit")
                continue
            text = open(out_html, encoding="utf-8").read()
            lines = text.split("\n")
            check("%s: a 62-item --inline render fits one default file read" % name,
                  len(lines) < 2000, "%d lines" % len(lines))
            check("%s: no single line is long enough to truncate on its own" % name,
                  max(len(l) for l in lines) < 8000,
                  "longest %d chars" % max(len(l) for l in lines))
            blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", text, re.S).group(1)
            payload = json.loads(blob)
            check("%s: the compact payload still parses" % name,
                  len(payload["items"]) == 62, len(payload.get("items", [])))
            check("%s: one line per item, not one line for all of them" % name,
                  blob.count("\n") >= 62, blob.count("\n"))
        finally:
            shutil.rmtree(d, ignore_errors=True)


def _filler():
    """Field lengths in the range a real write-up produces - the byte count is the test."""
    return {"head": "Arithmetic ties; the accepted cost matches the attached proposal total.",
            "facts": ["Cost Impact $412,880.00 = accepted $412,880.00 (status yes_known).",
                      "Proposal total $412,880.00 located verbatim on page 2 of the support.",
                      "Phase lines sum to $412,880.00; proposed $451,200.00, accepted lower."],
            "detail": ("Cost Impact is recorded as yes_known at $412,880.00 and the accepted "
                       "cost carries the same figure, so check 1 ties. The attached proposal "
                       "parsed as text and its total appears verbatim on page 2, so check 2 "
                       "ties to accepted rather than to proposed. The phase lines sum to the "
                       "same total. No placeholder value is present. Two narrative fields are "
                       "blank and neither prevents judging the cost." * 2),
            "context": "Commitment 4488213 · 6.08% complete · balance to finish $9,412,004.00",
            "warning": ("The proposal is dated eleven days after the change risk was raised "
                        "and its entitlement narrative names no RFI.")}


def _big_procore_log():
    items = {}
    for n in range(62):
        items["GenericToolItem:%d" % (900000 + n)] = dict(
            _filler(), itemId=str(900000 + n), projectId=str(4400 + n % 9),
            commitmentId=str(4488000 + n), supportRead=["PCI %d — proposal.pdf" % n],
            kind="icr", subtype="Internal Change Risk (88)", type="Internal Change Risk",
            docNo="ICR-%04d · CR-%03d" % (n, n),
            project="Campus %d - Building %d" % (n % 3 + 1, n % 6 + 1),
            counterparty="Example Mechanical Contractors of the Midwest LLC",
            amount=412880 + n * 1013, dueDate="2026-09-%02d" % (n % 28 + 1),
            step="Financial Analyst Review", responses=["Approve", "Revise and Resubmit"],
            verdict=("clear", "flagged")[n % 2], reviewedOn="2026-09-01",
            attachments=["Proposal-%04d-Final.pdf" % n])
    return {"lastCompletedRun": "2026-09-01", "lastRunTime": "2026-09-01 09:12",
            "suppressed": 41,
            "config": {"company": "0", "customTools": {
                "Internal Change Risk (88)": {"toolId": "88", "costFields": {}}}},
            "items": items}


def _big_netsuite_log():
    """Keyed by record id, and poContext/poWarning where Procore has context/warning."""
    items = {}
    for n in range(62):
        f = _filler()
        items[str(2530000 + n)] = {
            "type": "Bill", "docNo": "BILL-%05d" % n,
            "vendor": "Example Mechanical Contractors of the Midwest LLC",
            "amount": 412880 + n * 1013, "trandate": "2026-08-%02d" % (n % 28 + 1),
            "verdict": ("clear", "flagged")[n % 2], "reviewedOn": "2026-09-01",
            "head": f["head"], "facts": f["facts"], "detail": f["detail"],
            "poContext": f["context"], "poWarning": f["warning"],
            "poRef": "PO16093", "poLink": "linked",
            "attachmentFile": "Invoice-%05d.pdf" % n}
    return {"lastCompletedRun": "2026-09-01", "lastRunTime": "2026-09-01 09:12",
            "config": {"me": "0", "tool": "0", "account": "0"}, "items": items}


# ======================================================================
# NETSUITE RENDER PARITY - self-contained block (own helpers, prefix _nsrp).
# Parallel Procore lane edits this file too; keep these cases together.
# ======================================================================
def _nsrp_publish(items, tpl_edit=None):
    """Publish a NetSuite log in a temp copy of the assets, with --inline so the page carries its
    code whatever the shell's pin; return (rc, out, err, html)."""
    d = tempfile.mkdtemp()
    try:
        _copy_assets(NS, d)
        if tpl_edit:
            tp = os.path.join(d, "dashboard_template.html")
            edited = tpl_edit(open(tp, encoding="utf-8").read())
            open(tp, "w", encoding="utf-8").write(edited)
            _build_copy(d)
        json.dump({"lastCompletedRun": "2026-08-20", "lastRunTime": "2026-08-20 09:00",
                   "config": {"account": "1"}, "items": items},
                  open(os.path.join(d, "_netsuite_review_log.json"), "w"))
        out = os.path.join(d, "index.html")
        r = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py"),
                            "--inline", out], capture_output=True, text=True, timeout=60)
        html = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
        return r.returncode, r.stdout, r.stderr, html
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------ 19. field-run changes (owner ruling 2026-10-07)
def _publish_log(d, items, name="index.html", inline=True, log=None):
    """Publish a Procore log in `d`. `inline` (the default) passes --inline, so the page carries
    its code whatever the shell's pin, and every caller that reads the page sees the same page.
    `log`, when given, is the whole log file and `items` is not used, so a case can set a config."""
    _copy_assets(PC, d)
    if log is None:
        log = {"lastCompletedRun": "2026-10-07", "lastRunTime": "2026-10-07 09:00",
               "suppressed": 0, "config": {"company": "0", "icrToolId": "0"}, "items": items}
    json.dump(log, open(os.path.join(d, "_procore_review_log.json"), "w"))
    out = os.path.join(d, name)
    flags = ["--inline"] if inline else []
    r = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py")] + flags + [out],
                       capture_output=True, text=True, timeout=60)
    return r, out


def _base(**kw):
    b = {"itemId": "1", "projectId": "9", "commitmentId": "8", "kind": "icr",
         "type": "Internal Change Risk", "docNo": "#X-1", "project": "A - B",
         "counterparty": "V", "amount": 100, "step": "S", "responses": ["Yes"],
         "verdict": "clear", "head": "h", "facts": ["f"], "detail": "d", "context": "ctx",
         "warning": "w", "supportRead": ["a.pdf"]}
    b.update(kw)
    return b


def test_field_run():
    """Skipped rows are compact, the page carries no comments, no widget.html, a blank
    commitmentId is announced and linkless, and thin-warning ignores skipped rows."""
    d = tempfile.mkdtemp(dir=_run_folder())
    try:
        r, out = _publish_log(d, {
            "clr": _base(docNo="#CLR"), "flg": _base(docNo="#FLG", verdict="flagged"),
            "tie": _base(docNo="#TIE", verdict="tied"),
            "ung": _base(docNo="#UNG", verdict="ungated"),
            "skp": _base(docNo="#SKP", verdict="skipped", head="", facts=[],
                         supportCarried=["old.pdf"]),
            "Req:INV1": _base(docNo="#INV", kind="inv", commitmentId=""),
            "Req:CCO1": _base(docNo="#CCO", kind="cco", wfId="5", commitmentId=""),
            "skc": _base(docNo="#SKC", kind="com", commitmentId="402",
                         wfType="PurchaseOrderContract", verdict="skipped", head="", facts=[],
                         supportRead=["po.pdf"], supportCarried=["old.pdf"])})
        if r.returncode != 0:
            check("field run: publish script runs", False, (r.stderr or r.stdout)[-200:])
            return
        text = open(out, encoding="utf-8").read()
        log = r.stdout + r.stderr

        # 1. stripped page, intact markers
        check("field run: index.html carries no <!-- --> comment", "<!--" not in text)
        bad = [l for l in text.split(chr(10)) if l.lstrip().startswith("//")]
        check("field run: index.html has no line starting with //", not bad, bad[:1])
        check("field run: data sentinels intact",
              "/*__REVIEW_DATA__*/" in text and "/*__END__*/" in text)
        check("field run: <div id=\"__complete\" marker intact", '<div id="__complete"' in text)
        items = {i["doc"]: i for i in json.loads(
            re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", text, re.S).group(1))["items"]}
        check("field run: injected items intact", len(items) == 8, len(items))

        # 2. skipped is compact; the rest are not
        # The history keys (`hist`, `cause`, item 30) are the compact keys a skipped row may carry
        # beyond SKIPPED_KEYS; item 30 checks that they are there, so they are set aside here. The
        # expected keys are the constant itself (building-allow-list-is-the-constant). The icr row
        # is short of wf only: trim_unread keeps wf on com and cco rows alone.
        mod = _load_publish(PC, "field_run")
        keys = set(mod.SKIPPED_KEYS) - {"hist", "cause"}
        compact = set(items["#SKP"]) - {"hist", "cause"}
        icr_keys = keys - {"wf"}
        check("field run: skipped icr row carries exactly the compact keys it has",
              compact == icr_keys,
              "extra %s, missing %s" % (sorted(compact - icr_keys), sorted(icr_keys - compact)))
        com = set(items["#SKC"]) - {"hist", "cause"}
        check("field run: skipped com row carries every compact key, wf included",
              com == keys, "extra %s, missing %s" % (sorted(com - keys), sorted(keys - com)))
        must = {"id", "pid", "cid", "kind", "type", "doc", "vendor", "projLabel", "amt", "due",
                "verdict", "head", "toolId"}
        check("field run: skipped item keeps the keys the page reads",
              must <= compact, sorted(must - compact))
        for doc in ("#CLR", "#FLG", "#TIE", "#UNG"):
            it = items[doc]
            check("field run: %s keeps facts, detail, po, poWarn" % doc,
                  all(k in it for k in ("facts", "detail", "po", "poWarn")), sorted(it))

        # 3. no widget.html
        check("field run: publish writes no widget.html",
              not os.path.exists(os.path.join(d, "widget.html")))

        # 4. blank commitmentId
        for k in ("Req:INV1", "Req:CCO1"):
            check("field run: WARNING names %s (blank commitmentId)" % k,
                  any(l.startswith("WARNING") and k in l for l in log.splitlines()),
                  log[-300:])
        tpl = os.path.join(d, "dashboard_template.html")
        for kind in ("inv", "cco"):
            it = {"kind": kind, "pid": "9", "cid": "", "id": "1", "wf": "x"}
            html = render_item_row(tpl, it, fn_names=("recUrl",),
                                   call="JSON.stringify(recUrl(%s))" % json.dumps(it))
            check("field run: recUrl returns \"\" for %s with blank cid" % kind,
                  html == '""', html)

        # 5. thin warning ignores skipped
        thin = [l for l in log.splitlines() if "no head/facts" in l]
        check("field run: thin head/facts warning does not name a skipped item",
              not any("#SKP" in l for l in thin), thin)

    finally:
        shutil.rmtree(d, ignore_errors=True)


def _nsrp_bill(doc="BILL-1"):
    return {"type": "Bill", "docNo": doc, "vendor": "V", "amount": 1, "trandate": "8/1/2026",
            "verdict": "clear", "head": "h", "facts": ["f"], "detail": "d"}


def test_netsuite_published_page_is_stripped():
    """The published page ships no HTML comments and no whole-line `//` comments: they
    are dead bytes in the widget payload that has to be read and reproduced whole."""
    rc, out, err, html = _nsrp_publish({"7": _nsrp_bill()})
    check("netsuite strip: publish runs", rc == 0, (err or out)[-200:])
    check("netsuite strip: no HTML comments in the published page", "<!--" not in html,
          "first at %d" % html.find("<!--"))
    bad = [l.strip()[:60] for l in html.split("\n") if l.lstrip().startswith("//")]
    check("netsuite strip: no line starts with //", not bad, "%d, e.g. %r" % (len(bad), bad[:1]))
    blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", html, re.S)
    check("netsuite strip: data sentinels intact", blob is not None)
    check("netsuite strip: injected item intact",
          blob is not None and json.loads(blob.group(1))["items"][0]["doc"] == "BILL-1")
    check("netsuite strip: __complete marker intact", 'id="__complete"' in html)
    check("netsuite strip: integrity guard code intact",
          'getElementById("__complete")' in html)

def test_netsuite_blank_id_no_link():
    """A blank id must not build `...transaction.nl?id=` (a link to nothing) and the
    publish step must say which item lost its link. Choice: WARNING, not abort - the same
    pattern as a missing head/facts, which also leaves the verdict valid and the row thin."""
    if shutil.which("node"):
        fns = ("esc", "money", "recUrl", "parseNsDate", "ageDaysRaw", "ageDays",
               "poLine", "classify", "itemRow")
        tpl = os.path.join(NS, "assets/dashboard_template.html")
        for label, idval in (("empty", ""), ("undefined", None)):
            item = {"id": idval, "type": "Bill", "doc": "BILL-1", "vendor": "V", "amt": 100,
                    "trandate": None, "verdict": "clear", "head": "h", "facts": ["f"],
                    "po": "", "poWarn": "", "detail": "d", "att": "", "poLink": ""}
            if idval is None:
                del item["id"]
            html = render_item_row(tpl, item, fn_names=fns,
                                   call="itemRow(%s, classify(%s))" % (json.dumps(item),
                                                                        json.dumps(item)))
            check("netsuite blank id (%s): no ?id= link built" % label,
                  "?id=" not in html and "id=undefined" not in html, html[-200:])
            check("netsuite blank id (%s): no Open record anchor" % label,
                  "Open record" not in html, html[-200:])
    rc, out, err, html = _nsrp_publish({"": _nsrp_bill("BILL-NOID"), "8": _nsrp_bill("BILL-OK")})
    check("netsuite blank id: publish does not crash", rc == 0, (err or out)[-200:])
    check("netsuite blank id: WARNING names the item",
          "WARNING" in (out + err) and "BILL-NOID" in (out + err), (out + err)[-200:])
    check("netsuite blank id: the other item is not named in a warning",
          "BILL-OK" not in "".join(l for l in (out + err).splitlines() if "WARNING" in l))

    # Two blank-id items must not share a DOM key (det<key> / tog(<key>) would collide).
    rc, out, err, html = _nsrp_publish({"": _nsrp_bill("BILL-A"), " ": _nsrp_bill("BILL-B")})
    blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", html, re.S)
    its = json.loads(blob.group(1))["items"] if blob else []
    keys = [x.get("key") for x in its]
    check("netsuite blank id: two blank-id items get distinct payload keys",
          len(keys) == 2 and None not in keys and keys[0] != keys[1], repr(keys))
    if shutil.which("node") and len(keys) == 2 and None not in keys and keys[0] != keys[1]:
        fns = ("esc", "money", "recUrl", "parseNsDate", "ageDaysRaw", "ageDays",
               "poLine", "classify", "itemRow")
        tpl = os.path.join(NS, "assets/dashboard_template.html")
        rows = [render_item_row(tpl, x, fn_names=fns, call="itemRow(%s, classify(%s))"
                                % (json.dumps(x), json.dumps(x))) for x in its]
        d = [re.search(r'id="det([^"]*)"', r) for r in rows]
        t = [re.search(r"tog\(([^,]*),", r) for r in rows]
        check("netsuite blank id: rendered det/toggle ids differ",
              all(d) and all(t) and d[0].group(1) != d[1].group(1)
              and t[0].group(1) != t[1].group(1), repr([m and m.group(0) for m in d + t]))
    else:
        check("netsuite blank id: rendered det/toggle ids differ", False,
              "no distinct keys to render" if shutil.which("node") else "node missing")


# ------------------------------------ 44-46. Procore data trim (owner ruling 2026-12-03, safe cuts)
# publish_dashboard.py drops fields no page reads from every published Procore row. The page
# derives campus and bldg from projLabel when they are absent (dashboard.js, lines 9-13).
CUT_ALWAYS = ("step", "subtype", "key")
CUT_DOCS = ("#C-ICR-A", "#C-ICR-B", "#C-INV", "#C-CCO-A", "#C-CCO-B", "#C-PO", "#C-WO", "#C-SKP",
            "#C-PLAIN", "#C-KEEP-A", "#C-KEEP-B")
# A name with its own " · " derives a different campus and bldg from projLabel, so the row keeps
# both. Each pair here is what split_project reads from the name.
CUT_KEEP = {"#C-KEEP-A": ("North · Yard", "Hall 7"), "#C-KEEP-B": ("South", "Hall 8 · Annex")}


def _cut_items():
    """One Procore queue that reaches each row shape the cut treats differently: an icr with an
    attachment and no wfId, an icr with a wfId that differs from its id and no attachment, an inv,
    a cco with a wfId that differs from its id, an ungated cco with none, a PO and a WO with no
    wfId, and a skipped icr with only a carried file. Two campuses, and one item with no project
    name. Two items whose name has its own " · " keep campus and bldg, and a plain one drops both.
    Every item is built from `_base`."""
    return {
        "icr-att": _base(itemId="101", docNo="#C-ICR-A", project="Campus 1 - Building 1",
                         supportRead=["pci-1.pdf"]),
        "icr-wfid": _base(itemId="102", wfId="5002", docNo="#C-ICR-B", project="",
                          supportRead=[], supportCarried=["old-b.pdf"], verdict="flagged"),
        "Req:INV1": _base(itemId="201", kind="inv", commitmentId="7001", docNo="#C-INV",
                          project="Campus 2 - Building 1", supportRead=[]),
        "Req:CCO1": _base(itemId="301", kind="cco", commitmentId="7002", wfId="8001",
                          docNo="#C-CCO-A", project="Campus 2 - Building 1",
                          supportRead=["pkg-c.pdf"]),
        "Req:CCO2": _base(itemId="302", kind="cco", commitmentId="7002", docNo="#C-CCO-B",
                          project="Campus 2 - Building 1", supportRead=[]),
        "com-po": _base(itemId="401", kind="com", commitmentId="401",
                        wfType="PurchaseOrderContract", docNo="#C-PO",
                        project="Campus 1 - Building 1", supportRead=[]),
        "com-wo": _base(itemId="402", kind="com", commitmentId="402",
                        wfType="WorkOrderContract", docNo="#C-WO",
                        project="Campus 2 - Building 1", supportRead=["wo-d.pdf"]),
        "skp": _base(itemId="501", docNo="#C-SKP", project="Campus 1 - Building 1",
                     verdict="skipped", head="", facts=[], supportRead=[],
                     supportCarried=["old-e.pdf"]),
        "keep-a": _base(itemId="601", docNo="#C-KEEP-A", project="North · Yard - Hall 7",
                        supportRead=[]),
        "keep-b": _base(itemId="602", docNo="#C-KEEP-B", project="South - Hall 8 · Annex",
                        supportRead=[]),
        "plain": _base(itemId="603", docNo="#C-PLAIN", project="Campus 1 - Building 1",
                       supportRead=[]),
    }


def test_cut_always_fields():
    """A published Procore row carries none of step, subtype or key. The page never reads them.
    Every row is checked, the skipped rows too, because their compact list is a key set of its
    own. campus and bldg are checked in test_cut_conditional_fields."""
    d = tempfile.mkdtemp(dir=_run_folder())
    try:
        r, out = _publish_log(d, _cut_items())
        if r.returncode != 0:
            check("cut fields: publish script runs", False, (r.stderr or r.stdout)[-200:])
            return
        rows = _items_of(out)
        check("cut fields: every fixture item publishes a row", sorted(rows) == sorted(CUT_DOCS),
              sorted(rows))
        if sorted(rows) != sorted(CUT_DOCS):
            return
        kinds = {rows[doc]["kind"] for doc in CUT_DOCS}
        check("cut fields: the queue reaches icr, inv, cco, com and a skipped row",
              {"icr", "inv", "cco", "com"} <= kinds
              and any(rows[doc]["verdict"] == "skipped" for doc in CUT_DOCS), sorted(kinds))
        for field in CUT_ALWAYS:
            leaked = sorted(doc for doc in CUT_DOCS if field in rows[doc])
            check("cut fields: no published row carries '%s'" % field, not leaked, leaked)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_cut_conditional_fields():
    """wf stays on com and cco rows only. wfId goes only when it equals the record's id. An empty
    att or carried goes, and a non-empty one stays. campus and bldg go when projLabel derives them,
    and stay when the name has its own " · " and would derive them differently. Each rule is
    checked both ways, so a cut that drops too much goes red as well as one that drops too little."""
    wf_drop = ("#C-ICR-A", "#C-ICR-B", "#C-INV", "#C-SKP")
    wf_keep = ("#C-PO", "#C-WO", "#C-CCO-A", "#C-CCO-B")
    wfid_drop = ("#C-ICR-A", "#C-INV", "#C-CCO-B", "#C-PO", "#C-WO", "#C-SKP")
    wfid_keep = {"#C-ICR-B": "5002", "#C-CCO-A": "8001"}
    att_drop = ("#C-ICR-B", "#C-INV", "#C-CCO-B", "#C-PO", "#C-SKP")
    att_keep = {"#C-ICR-A": "pci-1.pdf", "#C-CCO-A": "pkg-c.pdf", "#C-WO": "wo-d.pdf"}
    carried_drop = ("#C-ICR-A", "#C-INV", "#C-CCO-A", "#C-CCO-B", "#C-PO", "#C-WO")
    carried_keep = {"#C-ICR-B": "old-b.pdf", "#C-SKP": "old-e.pdf"}
    d = tempfile.mkdtemp(dir=_run_folder())
    try:
        r, out = _publish_log(d, _cut_items())
        if r.returncode != 0:
            check("cut rules: publish script runs", False, (r.stderr or r.stdout)[-200:])
            return
        rows = _items_of(out)
        check("cut rules: every fixture item publishes a row", sorted(rows) == sorted(CUT_DOCS),
              sorted(rows))
        if sorted(rows) != sorted(CUT_DOCS):
            return
        leaked = sorted(doc for doc in wf_drop if "wf" in rows[doc])
        check("cut rules: wf is dropped from icr and inv rows", not leaked, leaked)
        lost = sorted(doc for doc in wf_keep if not rows[doc].get("wf"))
        check("cut rules: wf stays on com and cco rows", not lost, lost)
        leaked = sorted(doc for doc in wfid_drop if "wfId" in rows[doc])
        check("cut rules: wfId is dropped when it equals the record id", not leaked, leaked)
        lost = sorted(doc for doc, v in wfid_keep.items() if rows[doc].get("wfId") != v)
        check("cut rules: wfId stays when it differs from the record id", not lost, lost)
        leaked = sorted(doc for doc in att_drop if "att" in rows[doc])
        check("cut rules: an empty att is dropped", not leaked, leaked)
        lost = sorted(doc for doc, v in att_keep.items() if rows[doc].get("att") != v)
        check("cut rules: a non-empty att stays", not lost, lost)
        leaked = sorted(doc for doc in carried_drop if "carried" in rows[doc])
        check("cut rules: an empty carried is dropped", not leaked, leaked)
        lost = sorted(doc for doc, v in carried_keep.items() if rows[doc].get("carried") != v)
        check("cut rules: a non-empty carried stays", not lost, lost)
        lost = sorted(doc for doc, (camp, bldg) in CUT_KEEP.items()
                      if (rows[doc].get("campus"), rows[doc].get("bldg")) != (camp, bldg))
        check("cut rules: a name with its own ' · ' keeps campus and bldg", not lost, lost)
        leaked = sorted(doc for doc in CUT_DOCS if doc not in CUT_KEEP
                        and ("campus" in rows[doc] or "bldg" in rows[doc]))
        check("cut rules: campus and bldg go when projLabel derives them", not leaked, leaked)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _cut_before(mod, text, src_items):
    """Return (before, after) for a published page. `before` has each row's cut fields put back, the
    values the publish shapes from the log, read with the module's own split_project and WF. `after`
    is the page re-serialised by the module's own serialise. Both pages go through the same
    serialiser, so their only difference is the put-back fields."""
    head, tail = "/*__REVIEW_DATA__*/", "/*__END__*/"
    a = text.index(head) + len(head)
    b = text.index(tail)
    payload = json.loads(text[a:b])
    by_doc = {it["docNo"]: (key, it) for key, it in src_items.items()}
    for row in payload["items"]:
        key, it = by_doc[row["doc"]]
        kind = it.get("kind", "icr")
        campus, bldg = mod.split_project(it.get("project", ""))
        put_back = {"key": key, "subtype": it.get("subtype", ""), "step": it.get("step", ""),
                    "campus": campus, "bldg": bldg,
                    "wf": it.get("wfType") or mod.WF.get(kind, "GenericToolItem"),
                    "wfId": str(it.get("wfId", "") or it.get("itemId", "")),
                    "att": ", ".join(it.get("supportRead") or []),
                    "carried": ", ".join(it.get("supportCarried") or [])}
        for field, value in put_back.items():
            row.setdefault(field, value)
    before = text[:a] + mod.serialise(payload) + text[b:]
    after = text[:a] + mod.serialise(json.loads(text[a:b])) + text[b:]
    return before, after


def test_cut_render_same():
    """With the cut fields put back, the page renders the same rows, links and labels, and the cut
    leaves the 62-item page smaller. The clock is pinned: no day count reads the real date (P5).
    The mixed queue has a skipped row whose compact list hid step, campus and bldg before the cut,
    so its bytes are not compared, only its render. Its two keep rows render their own campus and
    bldg, which the cut leaves in place. The empty queue is a control (P8)."""
    mod = _load_publish(PC, "cut_render")
    now = (2026, 12, 3, 12)
    queues = (
        ("mixed", _cut_items(), None, ("Campus 1", "Campus 2", "North · Yard", "South"),
         ("/tools/invoicing/requisitions/", "commitment_contract_change_orders/",
          "/project/commitments/work_order_contracts/",
          "/project/commitments/purchase_order_contracts/", "/tools/generic-tool/details/")),
        ("full", None, _big_procore_log(), ("Campus 1", "Campus 2", "Campus 3"),
         ("/tools/generic-tool/details/",)),
        ("empty", {}, None, (), ()),
    )
    for label, items, log, campuses, links in queues:
        d = tempfile.mkdtemp(dir=_run_folder())
        try:
            r, out = _publish_log(d, items, log=log)
            if r.returncode != 0:
                check("cut render (%s): publish script runs" % label, False,
                      (r.stderr or r.stdout)[-200:])
                continue
            src = (log or {"items": items})["items"]
            text = open(out, encoding="utf-8").read()
            before, after = _cut_before(mod, text, src)
            before_path = os.path.join(d, "before.html")
            open(before_path, "w", encoding="utf-8").write(before)
            got = _render_page(out, now=now)[0]
            was = _render_page(before_path, now=now)[0]
            joined = "".join(got.values())

            docs = [it["docNo"] for it in src.values()]
            missing = [doc for doc in docs if doc not in joined]
            check("cut render (%s): every item renders a row" % label, not missing, missing[:3])
            gone = [l for l in links if l not in joined]
            check("cut render (%s): each record link renders" % label, not gone, gone)
            camps = [c for c in campuses if c not in got.get("fCampus", "")]
            check("cut render (%s): each campus label renders" % label, not camps, camps)
            diff = sorted(k for k in set(got) | set(was) if got.get(k) != was.get(k))
            check("cut render (%s): same rows, links and labels with the cut fields put back"
                  % label, not diff, diff)

            saved = len(before.encode("utf-8")) - len(after.encode("utf-8"))
            if label == "full":
                check("cut bytes (full): the 62-item page is smaller with the cut", saved > 0,
                      "%d bytes saved" % saved)
            if label == "empty":
                check("cut bytes (empty): an empty queue is no larger", saved >= 0, saved)
        finally:
            shutil.rmtree(d, ignore_errors=True)


def test_stripped_js_parses():
    """Publishing strips comments from the inlined script. Parse every inline <script> of the
    published page with `node --check`. The mutated copy adds an unclosed JS string, which the
    build copies whole, so its page must fail to parse.
    (NetSuite strips only once PR #42 lands; until then its half passes trivially.)"""
    def unclosed(t):
        # Mutation of the script that gets inlined: a JS string that never closes on its line. The
        # build copies a string to its line end, so the inlined script no longer parses.
        return t + "var __m1 = 'never closes;\n"

    for name, root, log, stem, target, mutate in (
            ("procore", PC, _big_procore_log(), "_procore_review_log.json", None, None),
            ("procore (mutated copy, must be red)", PC, _big_procore_log(),
             "_procore_review_log.json", "dashboard.js", unclosed),
            ("netsuite", NS, _big_netsuite_log(), "_netsuite_review_log.json", None, None)):
        d = tempfile.mkdtemp(dir=_run_folder())
        try:
            _copy_assets(root, d)
            if mutate:
                tp = os.path.join(d, target)
                open(tp, "w", encoding="utf-8").write(mutate(open(tp, encoding="utf-8").read()))
                _build_copy(d)
            json.dump(log, open(os.path.join(d, stem), "w"))
            out = os.path.join(d, "index.html")
            r = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py"),
                                "--inline", out], capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                check("%s: publish runs (js parse)" % name, False, (r.stderr or r.stdout)[-200:])
                continue
            html = open(out, encoding="utf-8").read()
            scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
            bad = []
            for n, body in enumerate(scripts):
                path = os.path.join(d, "s%d.js" % n)
                open(path, "w", encoding="utf-8").write(body)
                c = subprocess.run(["node", "--check", path], capture_output=True, text=True)
                if c.returncode != 0:
                    bad.append(c.stderr.strip()[:200])
            if mutate:
                check("%s: the mutant reached the --inline page" % name,
                      "var __m1 = 'never closes;" in html, "mutant line missing from the page")
                check("%s (--inline page): the guard goes red on an inline script that does not parse"
                      % name, bool(bad), "mutated page still parsed")
                continue
            check("%s: every inline script of the --inline page parses" % name,
                  bool(scripts) and not bad, bad[:1] or "no inline script found")
        finally:
            shutil.rmtree(d, ignore_errors=True)


# ------------------------------------------------- 20-23. Procore hang guards
# Contract the builder must match (2026-10-09 incident: a fan-out never settled,
# the call held to the four-minute ceiling, and the next calls timed out):
#   window.__deadline(tasks, ms, cap)  -> Promise<Array>, never rejects.
#     tasks: [{key, run}], run() returns a Promise of a record {state, ...}.
#     cap:   concurrent runs, default 8.
#     A finished task's record is returned unchanged, with `key` added.
#     A rejected task, or one unfinished or unstarted at `ms`, is {key, state:'failed', code}.
#     Results come back in input order. The call returns at `ms` even if a run never settles.
def _procore_js_blocks():
    src = open(os.path.join(PC, "SKILL.md"), encoding="utf-8").read()
    return src, [(m.group(1), m.start(1)) for m in re.finditer(r"```javascript\n(.*?)```", src, re.S)]


def _fetch_offenders():
    """Every `fetch(` in a Procore javascript block, and the ones with no AbortSignal.timeout.
    Returns (calls seen, offender strings naming the SKILL.md line)."""
    src, blocks = _procore_js_blocks()
    seen, bad = 0, []
    for body, base in blocks:
        for f in re.finditer(r"\bfetch\s*\(", body):
            seen += 1
            start = f.end() - 1                      # the "(" that opens the arguments
            depth, end = 0, len(body) - 1
            for j in range(start, len(body)):
                if body[j] == "(":
                    depth += 1
                elif body[j] == ")":
                    depth -= 1
                    if depth == 0:
                        end = j
                        break
            call = body[start:end + 1]
            if not re.search(r"signal\s*:\s*AbortSignal\.timeout\s*\(", call):
                line = src.count("\n", 0, base + f.start()) + 1
                bad.append("line %d: %s" % (line, " ".join(call.split())[:80]))
    return seen, bad


def test_fetch_timeouts():
    seen, bad = _fetch_offenders()
    check("procore: the guard finds the fetch calls in the SKILL.md code", seen >= 1,
          "no fetch( found in any javascript block")
    check("procore: every fetch in a SKILL.md code block passes `signal: AbortSignal.timeout(...)`",
          not bad, "; ".join(bad))


def test_deadline_helper():
    src, blocks = _procore_js_blocks()
    bodies = [b for b, _ in blocks if "window.__deadline" in b]
    if not bodies:
        check("procore: SKILL.md defines the whole-call deadline helper `window.__deadline`",
              False, "no javascript block assigns window.__deadline")
        return
    harness = r"""
var window = {};
""" + bodies[0] + r"""
const never = () => new Promise(() => {});
const settle = (rec) => async () => rec;
(async () => {
  const out = {typeofFn: typeof window.__deadline};
  const t0 = Date.now();
  // A: a stuck task, a finished ok, a finished empty, a rejected task. cap 4, ms 400.
  const A = await window.__deadline([
    {key:'hang', run: never},
    {key:'ok1',  run: settle({state:'ok', can:true})},
    {key:'emp',  run: settle({state:'empty'})},
    {key:'boom', run: async () => { throw new Error('net down'); }},
  ], 400, 4);
  out.A = {elapsed: Date.now() - t0, res: A};
  // B: cap 1, so the second task is queued behind a stuck one and never starts. ms 400.
  const t1 = Date.now();
  const B = await window.__deadline([
    {key:'ok1',  run: settle({state:'ok', can:true})},
    {key:'hang', run: never},
    {key:'late', run: settle({state:'ok', can:false})},
  ], 400, 1);
  out.B = {elapsed: Date.now() - t1, res: B};
  // C: everything settles well inside ms. The call must not sit out the whole deadline.
  const t2 = Date.now();
  const C = await window.__deadline([
    {key:'ok1', run: settle({state:'ok', can:true})},
    {key:'emp', run: settle({state:'empty'})},
  ], 5000, 8);
  out.C = {elapsed: Date.now() - t2, res: C};
  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({error: String(e)})); });
"""
    try:
        rc, out, err = run_node(harness)
    except subprocess.TimeoutExpired:
        check("procore: `window.__deadline` returns under node", False,
              "the harness was still running after 60 s - the helper hung")
        return
    if rc != 0 or not out.startswith("{"):
        check("procore: `window.__deadline` runs under node", False,
              (err or out)[:200] or "no result printed: the call never settled")
        return
    r = json.loads(out)
    if "error" in r:
        check("procore: `window.__deadline` runs under node", False, r["error"][:200])
        return
    by = lambda rows, k: next((x for x in rows if x.get("key") == k), None)
    st = lambda rows, k: (by(rows, k) or {}).get("state")
    A, B, C = r["A"], r["B"], r["C"]
    check("procore: `__deadline` is a function on window", r["typeofFn"] == "function",
          "typeof window.__deadline = %s" % r["typeofFn"])
    check("deadline: returns within the deadline when a task never settles",
          A["elapsed"] < 400 + 1000, "took %d ms for ms=400" % A["elapsed"])
    check("deadline: a task that never settles is `failed`",
          by(A["res"], "hang") is not None and by(A["res"], "hang").get("state") == "failed",
          by(A["res"], "hang"))
    check("deadline: a finished ok keeps `ok` and its own fields",
          by(A["res"], "ok1") is not None and by(A["res"], "ok1").get("state") == "ok"
          and by(A["res"], "ok1").get("can") is True, by(A["res"], "ok1"))
    check("deadline: a finished empty stays `empty`, distinct from `failed`",
          by(A["res"], "emp") is not None and by(A["res"], "emp").get("state") == "empty",
          by(A["res"], "emp"))
    check("deadline: a rejected task is `failed`",
          by(A["res"], "boom") is not None and by(A["res"], "boom").get("state") == "failed",
          by(A["res"], "boom"))
    check("deadline: one result per task, in input order",
          [x.get("key") for x in A["res"]] == ["hang", "ok1", "emp", "boom"],
          [x.get("key") for x in A["res"]])
    check("deadline: a task queued behind a stuck one is `failed`, not dropped",
          [x.get("key") for x in B["res"]] == ["ok1", "hang", "late"]
          and st(B["res"], "late") == "failed" and st(B["res"], "ok1") == "ok",
          B["res"])
    check("deadline: returns at ms with a queued task still unstarted",
          B["elapsed"] < 400 + 1000, "took %d ms for ms=400" % B["elapsed"])
    check("deadline: returns at once when every task settles before ms",
          C["elapsed"] < 2000 and [x.get("state") for x in C["res"]] == ["ok", "empty"],
          "took %d ms, states %s" % (C["elapsed"], [x.get("state") for x in C["res"]]))


def test_step3_previous_requisition():
    src = open(os.path.join(PC, "SKILL.md"), encoding="utf-8").read()
    m = re.search(r"^## Step 3[^\n]*\n(.*?)^## Step 4", src, re.S | re.M)
    check("procore: Step 3 section is located", bool(m), "no `## Step 3` heading before `## Step 4`")
    sec = m.group(1) if m else ""
    check("procore: Step 3 names the previous-requisition read, "
          "`GET /rest/v1.1/requisitions/<previous_requisition_id>`",
          "GET /rest/v1.1/requisitions/<previous_requisition_id>" in sec,
          "Step 3 names previous_requisition_id only as a field to read, not as a GET")
    check("procore: Step 3 places that read inside the pool/deadline shape (`__deadline`)",
          "__deadline" in sec, "Step 3 never names __deadline")


def _has_stuck_rule(text):
    """True when one bullet rule (a `- ` line and its continuation lines) names `stuck`,
    `tabs_context_mcp`, and the case where every read of a call failed by timeout.
    Helper-neutral on purpose: a shared block never names a per-domain helper (D53)."""
    rules, cur = [], None
    for line in text.split("\n"):
        if line.startswith("- "):
            cur = [line]
            rules.append(cur)
        elif not line.strip():
            cur = None
        elif cur is not None:
            cur.append(line)
    return any("stuck" in r and "tabs_context_mcp" in r
               and re.search(r"(?i)\b(every|all) (reads?|tasks?)\b[^.]*\bfail[^.]*"
                             r"(timeout|timed[- ]out|time-?out)", r)
               for r in ("\n".join(x) for x in rules))


def test_midrun_stop_rule():
    block = open(os.path.join(REPO, "plugins/_shared/skill-chrome-first-call.block"),
                 encoding="utf-8").read()
    src = open(os.path.join(PC, "SKILL.md"), encoding="utf-8").read()
    m = re.search(r"<!--__SHARED:skill-chrome-first-call__-->(.*?)"
                  r"<!--__END_SHARED:skill-chrome-first-call__-->", src, re.S)
    synced = m.group(1) if m else ""
    want = ("one rule names `stuck`, `tabs_context_mcp`, and the case where every read of a "
            "call failed by timeout counts as a stuck call")
    check("shared block skill-chrome-first-call (plugins/_shared): " + want,
          _has_stuck_rule(block), "no single rule carries all of those")
    check("procore SKILL.md: the synced skill-chrome-first-call region carries the same rule",
          _has_stuck_rule(synced), "the synced region has no such rule, or the marker is missing")
    check("shared block skill-chrome-first-call does not name `__deadline` (D53, helper-neutral)",
          "__deadline" not in block, "the shared block names a Procore-only helper")
    check("procore SKILL.md: the synced skill-chrome-first-call region does not name `__deadline`",
          "__deadline" not in synced, "the synced region names a Procore-only helper")


TIMEOUT_RE = re.compile(r"(?i)time-?outs?|timed[- ]out|times?[- ]out|hits its|abort")
RETRY_RE = re.compile(r"(?i)\bretr(?:y|ies|ied|ying)\b|\bre-?fetch\b|\bre-?attempt")
NEG_RE = re.compile(r"(?i)\bnot\b|\bnever\b|\bno\b|\bnor\b")


def _retry_timeout_pairs(src):
    """Sentences and table cells that pair a retry with a timeout and never say the retry
    does not apply. Split on sentence ends, newlines and pipes, so a table row's cells are
    judged apart and a correctly negated sentence is not a false alarm."""
    pieces = re.split(r"(?<=[.!?])\s+|\n|\|", src)
    return [p.strip()[:120] for p in pieces
            if TIMEOUT_RE.search(p) and RETRY_RE.search(p) and not NEG_RE.search(p)]


def test_retry_timeout_pairing():
    src = open(os.path.join(PC, "SKILL.md"), encoding="utf-8").read()
    bad = _retry_timeout_pairs(src)
    check("procore: no sentence or table cell pairs a retry with a timeout unnegated",
          not bad, "; ".join(bad))
    rows = [l for l in src.split("\n") if l.startswith("| `expired`")]
    trigger = rows[0].split("|")[2] if rows else ""
    check("procore: the `expired` row's trigger cell says a timeout is not expired",
          "not a timeout" in trigger, "trigger cell: %r" % trigger.strip()[:100])


def test_step4_dispatch_under_deadline():
    _, blocks = _procore_js_blocks()
    disp = [b for b, _ in blocks if "pdf.min.mjs" in b]
    check("procore: the Step 4 carrier-tab dispatch block (fetches location.href, runs pdf.js) is found",
          bool(disp), "no javascript block loads pdf.min.mjs")
    check("procore: the Step 4 carrier-tab dispatch runs inside `__deadline`",
          any("location.href" in b and "__deadline(" in b for b in disp),
          "the block that fetches location.href and runs pdf.js calls no __deadline")


# Timeout classes, run under node with a stubbed AbortSignal.timeout and a stubbed fetch.
# The stub signal aborts after 30 ms with a TimeoutError reason, as a browser's
# AbortSignal.timeout does. The fetch mock then rejects with the name under test.
_SIGNAL_TIMES_OUT = ("AbortSignal.timeout = function(ms){ const c = new AbortController(); "
                     "setTimeout(function(){ c.abort(new DOMException('signal timed out', "
                     "'TimeoutError')); }, 30); return c.signal; };")
_SIGNAL_NEVER = "AbortSignal.timeout = function(ms){ return new AbortController().signal; };"


def _fetch_rejects_after_abort(name):
    return ("globalThis.fetch = function(u, o){ return new Promise(function(res, rej){ "
            "o.signal.addEventListener('abort', function(){ rej(new DOMException("
            "'The operation was aborted.', '%s')); }); }); };" % name)


def _brace_body(src, marker):
    """The `{ ... }` body of the function that follows `marker`, by brace balancing."""
    i = src.index(marker)
    start = src.index("{", i)
    depth = 0
    for j in range(start, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    sys.exit("ABORT: unbalanced braces after %r" % marker)


def _procore_dispatch_outcome(signal_stub, fetch_stub):
    """Run Step 4's carrier-tab dispatch (the block that loads pdf.min.mjs) under node,
    inside the real __deadline and __sniff from SKILL.md. Returns the record it resolves to."""
    _, blocks = _procore_js_blocks()
    deadline = [b for b, _ in blocks if "window.__deadline = function" in b]
    sniff = [b for b, _ in blocks if "window.__sniff = function" in b]
    disp = [b for b, _ in blocks if "pdf.min.mjs" in b]
    if not (deadline and sniff and disp):
        return {"error": "missing block: deadline=%d sniff=%d dispatch=%d"
                % (len(deadline), len(sniff), len(disp))}
    harness = ("var window = {};\nvar location = {href: 'https://app.procore.com/carrier.pdf'};\n"
               + deadline[0] + "\n" + sniff[0] + "\n" + signal_stub + "\n" + fetch_stub + "\n"
               + "(async function(){\n" + disp[0] + "\n})().then(function(v){"
               " console.log(JSON.stringify({ok: true, v: v, calls: globalThis.__calls || 0})); },"
               " function(e){ console.log(JSON.stringify({ok: false, err: String(e)})); });\n")
    try:
        rc, out, err = run_node(harness)
    except subprocess.TimeoutExpired:
        return {"error": "the dispatch never settled within 60 s"}
    if rc != 0 or not out.startswith("{"):
        return {"error": (err or out)[:200] or "no result printed"}
    return json.loads(out)


def test_procore_dispatch_timeout_classes():
    cases = [
        ("a fetch rejected AbortError after its signal timed out",
         _SIGNAL_TIMES_OUT, _fetch_rejects_after_abort("AbortError")),
        ("a fetch rejected TimeoutError after its signal timed out",
         _SIGNAL_TIMES_OUT, _fetch_rejects_after_abort("TimeoutError")),
    ]
    for label, sig, fet in cases:
        r = _procore_dispatch_outcome(sig, fet)
        if "error" in r:
            check("procore dispatch, %s: runs under node" % label, False, r["error"])
            continue
        v = r.get("v") or {}
        code = str(v.get("code", ""))
        ok = (r.get("ok") is True and v.get("state") == "failed"
              and (code == "deadline" or code.startswith("TimeoutError")))
        check("procore dispatch, %s: the timed-out outcome, never `expired`" % label, ok,
              "resolved %s" % json.dumps(r)[:200])
    r = _procore_dispatch_outcome(_SIGNAL_NEVER, "globalThis.fetch = async function(){ "
                                  "throw new TypeError('Failed to fetch'); };")
    if "error" in r:
        check("procore dispatch, a network drop with the signal not aborted: runs under node",
              False, r["error"])
    else:
        v = r.get("v") or {}
        check("procore dispatch, a TypeError network drop with the signal not aborted is `expired`",
              r.get("ok") is True and v.get("state") == "expired", "resolved %s" % json.dumps(r)[:200])


def test_netsuite_open_timeout():
    ns = os.path.join(NS, "SKILL.md")
    src = open(ns, encoding="utf-8").read()
    if "window.__open = async function" not in src:
        check("netsuite: `window.__open` is present in SKILL.md", False, "no window.__open")
        return
    body = _brace_body(src, "window.__open = async function")

    def run(signal_stub, fetch_stub):
        harness = ("var window = {};\n"
                   "var m = {GlobalWorkerOptions: {}, getDocument: function(){ return {promise: "
                   "Promise.resolve({numPages: 2})}; }};\n"
                   + signal_stub + "\n" + fetch_stub + "\n" + body + ";\n"
                   "window.__open('/x').then(function(v){ console.log(JSON.stringify({ok: true, v: v})); },"
                   " function(e){ console.log(JSON.stringify({ok: false, err: String(e)})); });\n")
        try:
            rc, out, err = run_node(harness)
        except subprocess.TimeoutExpired:
            return {"error": "__open never settled within 60 s"}
        if rc != 0 or not out.startswith("{"):
            return {"error": (err or out)[:200] or "no result printed"}
        return json.loads(out)

    for name in ("AbortError", "TimeoutError"):
        r = run(_SIGNAL_TIMES_OUT, _fetch_rejects_after_abort(name))
        if "error" in r:
            check("netsuite __open, a %s after timeout: runs under node" % name, False, r["error"])
            continue
        v = r.get("v") or {}
        check("netsuite __open, a %s after its signal timed out: returns the named `timed out` state"
              % name,
              r.get("ok") is True and isinstance(v, dict) and v.get("state") == "timed out",
              "got %s" % json.dumps(r)[:200])
    r = run(_SIGNAL_NEVER, "globalThis.fetch = async function(){ return {arrayBuffer: async function(){ "
                           "return new ArrayBuffer(4); }}; };")
    check("netsuite __open, a read that completes still returns the page count (2)",
          r.get("ok") is True and r.get("v") == 2, json.dumps(r)[:200])


def test_procore_read_failed_body():
    """fetch resolves, then arrayBuffer() rejects with a non-timeout error before the 20 s
    signal. The outcome is `read failed`: a failed, never `expired`, never retried."""
    body_err = ("globalThis.__calls = 0; globalThis.fetch = async function(){ "
                "globalThis.__calls++; return {arrayBuffer: async function(){ "
                "throw new TypeError('body stream errored'); }}; };")
    r = _procore_dispatch_outcome(_SIGNAL_NEVER, body_err)
    if "error" in r:
        check("procore dispatch, a body read error: runs under node", False, r["error"])
        return
    v = r.get("v") or {}
    code = str(v.get("code", ""))
    check("procore dispatch, a body read error after a resolved fetch is `failed` (read failed)",
          r.get("ok") is True and v.get("state") == "failed"
          and code != "deadline" and not code.startswith("TimeoutError"),
          "resolved %s" % json.dumps(r)[:200])
    check("procore dispatch, a body read error is never `expired`",
          v.get("state") != "expired", "resolved %s" % json.dumps(r)[:200])
    check("procore dispatch, a body read error is never retried (one fetch)",
          r.get("calls") == 1, "fetch calls: %s" % r.get("calls"))


def test_netsuite_stale_doc_and_caller():
    ns = os.path.join(NS, "SKILL.md")
    src = open(ns, encoding="utf-8").read()
    if "window.__open = async function" not in src:
        check("netsuite: `window.__open` is present in SKILL.md", False, "no window.__open")
        return
    body = _brace_body(src, "window.__open = async function")
    harness = ("var window = {};\n"
               "var m = {GlobalWorkerOptions: {}, getDocument: function(){ return {promise: "
               "Promise.resolve({numPages: 2})}; }};\n"
               "var __n = 0;\n"
               "AbortSignal.timeout = function(ms){ const c = new AbortController(); __n++;\n"
               "  if (__n > 1) setTimeout(function(){ c.abort(new DOMException('signal timed out',"
               " 'TimeoutError')); }, 30);\n"
               "  return c.signal; };\n"
               "var __calls = 0;\n"
               "globalThis.fetch = function(u, o){ __calls++; if (__calls === 1) return Promise.resolve("
               "{arrayBuffer: async function(){ return new ArrayBuffer(4); }});\n"
               "  return new Promise(function(res, rej){ o.signal.addEventListener('abort', function(){"
               " rej(new DOMException('The operation was aborted.', 'AbortError')); }); }); };\n"
               + body + ";\n"
               "(async function(){\n"
               "  const first = await window.__open('/a');\n"
               "  const second = await window.__open('/b');\n"
               "  return {first: first, second: second, doc: window.__doc};\n"
               "})().then(function(v){ console.log(JSON.stringify({ok: true, v: v,"
               " docIsNull: v.doc === null})); },"
               " function(e){ console.log(JSON.stringify({ok: false, err: String(e)})); });\n")
    try:
        rc, out, err = run_node(harness)
    except subprocess.TimeoutExpired:
        check("netsuite __open, stale doc: runs under node", False, "never settled within 60 s")
        return
    if rc != 0 or not out.startswith("{"):
        check("netsuite __open, stale doc: runs under node", False, (err or out)[:200])
        return
    r = json.loads(out)
    v = r.get("v") or {}
    check("netsuite __open: a timed-out read after a good one leaves window.__doc === null",
          r.get("ok") is True and r.get("docIsNull") is True,
          "after the timed-out read window.__doc is %s" % json.dumps(v.get("doc")) if r.get("ok")
          else r.get("err", "")[:200])
    check("netsuite __open: the first read still returns the page count (2)",
          v.get("first") == 2, "first = %s" % json.dumps(v.get("first")))

    # Caller: the paragraph that calls window.__open must branch on the object return.
    m = re.search(r"Then call `await window\.__open\('<path>'\)`[^\n]*", src)
    para = m.group(0) if m else ""
    check("netsuite caller: the step that calls window.__open names the `state` of its return",
          bool(m) and re.search(r"\bstate\b", para) is not None,
          "the caller passes the return on as a page count with no state branch")
    check("netsuite caller: the step names the `timed out` state as not a page count",
          "timed out" in para, "the caller never names the `timed out` state")


# ------------------------------------------------ render fixes (owner rulings 2026-10-21)
# The guard harness runs the shell's first inline script (the integrity guard) in node against a
# stub document, on a virtual clock. Timers are a queue with due times: a step advances time, and
# only the timers due by then fire, in order. A timer armed with a delay waits for that delay, so a
# 1.5 s or 8 s timeout is exercised, not dropped. Each step is one of: ["code"] (the page's own
# script ran to its last line and set __dashOK), ["dcl"] (DOMContentLoaded fires), ["settle", bad]
# (a CDN tag's load or error event calls __dashSettle), ["advance", ms], or ["snap", label].
# A snap records the banners in the document, whether the page body .wrap is hidden, and every
# delay armed so far, so an assert can show the timer it depends on was armed.
# With LOADER_ON (a page that holds #dash-loader), the loader's own body is held back and runs on
# ["loader"]: until it runs, no script[data-dash] is in the document. Otherwise the element is absent.
GUARD_HARNESS = """
var STEPS = %(steps)s, COMPLETE = %(complete)s, STATE = %(state)s, TAGS = %(tags)s, LOADER_ON = %(loader)s;
var now = 0, seq = 0, timers = [], armed = [], dcl = [], shown = [], snaps = [];
var WRAP = {style: {}, hidden: false};
var window = {};
var setTimeout = function(f, ms){ var id = ++seq; armed.push(ms || 0);
  timers.push({id: id, due: now + (ms || 0), f: f}); return id; };
var clearTimeout = function(id){ timers = timers.filter(function(t){ return t.id !== id; }); };
function advance(ms){
  var end = now + ms, fired = 0;
  for (;;) {
    var idx = -1;
    for (var i = 0; i < timers.length; i++) {
      var t = timers[i];
      if (t.due <= end && (idx < 0 || t.due < timers[idx].due ||
          (t.due === timers[idx].due && t.id < timers[idx].id))) idx = i;
    }
    if (idx < 0) break;
    if (++fired > 1000) throw new Error("timers never settle");
    var next = timers.splice(idx, 1)[0];
    now = next.due;
    next.f();
  }
  now = end;
}
function wrapHidden(){
  return WRAP.style.display === "none" || WRAP.style.visibility === "hidden" || WRAP.hidden === true;
}
var created = [];
function Elem(tag){ this.tag = tag; this.style = {}; this.attrs = {}; this.listeners = {}; }
Elem.prototype.setAttribute = function(k, v){ this.attrs[k] = String(v); };
Elem.prototype.getAttribute = function(k){ return this.attrs.hasOwnProperty(k) ? this.attrs[k] : null; };
Elem.prototype.addEventListener = function(t, f){ (this.listeners[t] = this.listeners[t] || []).push(f); };
function prop(el, k){ return el[k] !== undefined ? el[k] : el.attrs[k]; }
function ser(el){ return {tag: el.tag, src: prop(el, "src"), integrity: prop(el, "integrity"),
  crossOrigin: el.crossOrigin !== undefined ? el.crossOrigin : el.attrs.crossorigin,
  dash: el.attrs["data-dash"]}; }
function put(isBody, el){
  if (!el || !el.tag) return el;
  if (el.tag === "script") created.push(el);
  else if (isBody) shown.unshift(el);
  return el;
}
function Parent(tag, isBody){
  return {tag: tag, firstChild: null,
    appendChild: function(el){ return put(isBody, el); },
    append: function(el){ put(isBody, el); },
    insertBefore: function(el){ return put(isBody, el); },
    removeChild: function(el){ var i = shown.indexOf(el); if (i >= 0) shown.splice(i, 1); return el; }};
}
var document = {
  readyState: STATE,
  getElementById: function(id){
    if (id === "__complete") return COMPLETE ? {} : null;
    return id === "dash-loader" && LOADER_ON ? {} : null; },
  querySelector: function(sel){
    if (sel === "head") return document.head;
    if (sel === "body") return document.body;
    if (sel === "script[data-dash]") return created.filter(function(el){
      return el.tag === "script" && el.attrs["data-dash"] !== undefined; })[0] || null;
    return /wrap/.test(sel) ? WRAP : null; },
  querySelectorAll: function(sel){
    return sel === "[data-dash]" ? TAGS.concat(created.filter(function(el){
      return el.attrs["data-dash"] !== undefined; })) : (/wrap/.test(sel) ? [WRAP] : []); },
  getElementsByClassName: function(name){ return name === "wrap" ? [WRAP] : []; },
  getElementsByTagName: function(t){
    return t === "head" ? [document.head] : (t === "body" ? [document.body] : []); },
  createElement: function(tag){ return new Elem(String(tag).toLowerCase()); },
  head: Parent("head", false),
  documentElement: Parent("html", false),
  body: Parent("body", true),
  addEventListener: function(t, f){ if (t === "DOMContentLoaded") dcl.push(f); }};
"""

GUARD_RUN = r"""
STEPS.forEach(function(s){
  if (s[0] === "code") window.__dashOK = true;
  else if (s[0] === "dcl") dcl.forEach(function(f){ f(); });
  else if (s[0] === "advance") advance(s[1]);
  else if (s[0] === "settle") window.__dashSettle(s[1]);
  else if (s[0] === "loader") LOADER_RUN();
  else if (s[0] === "fire") created.forEach(function(el){
    var ev = {type: s[1], target: el};
    if (typeof el["on" + s[1]] === "function") el["on" + s[1]](ev);
    (el.listeners[s[1]] || []).forEach(function(f){ f(ev); });
  });
  else if (s[0] === "snap") snaps.push({label: s[1], now: now, armed: armed.slice(),
    wrapHidden: wrapHidden(), created: created.map(ser),
    banners: shown.map(function(el){
      return {text: el.textContent, style: el.style, className: el.className || ""}; })});
});
console.log(JSON.stringify(snaps).replace(/[\u0080-￿]/g, function(c){
  return "\\u" + ("000" + c.charCodeAt(0).toString(16)).slice(-4); }));
"""


class _Page(HTMLParser):
    """What the checks read from a page: every start tag with its attributes, and the body of each
    inline script (one with no src), in document order, with that script's id in `ids`. Script
    bodies are CDATA to the parser."""
    def __init__(self):
        HTMLParser.__init__(self)
        self.tags, self.bodies, self.ids, self._body, self._id = [], [], [], None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        if tag == "script":
            self._body = None if "src" in a else ""
            self._id = a.get("id")

    def handle_data(self, data):
        if self._body is not None:
            self._body += data

    def handle_endtag(self, tag):
        if tag == "script" and self._body is not None:
            self.bodies.append(self._body)
            self.ids.append(self._id)
            self._body = None


def _parse(html):
    p = _Page()
    p.feed(html)
    p.close()
    return p


def _dash_elements(html):
    """Every start tag that carries data-dash, as (tag, attrs): the tags the guard counts."""
    return [(t, a) for t, a in _parse(html).tags if "data-dash" in a]


def _scripts_with_src(html):
    """The attributes of every <script> that names a src. A written dashboard.js tag is one."""
    return [a for t, a in _parse(html).tags if t == "script" and "src" in a]


def _harness_run(js, steps, state, complete, tags, loader=False, loader_js=""):
    """Run `js` on the guard harness through `steps`. Returns (rc, stdout, stderr). `tags` is the
    number of data-dash elements the document holds before any script runs. With `loader`, the
    page holds #dash-loader and `loader_js` is that script's body, which runs on a ["loader"] step."""
    head = GUARD_HARNESS % {"steps": json.dumps(steps), "complete": "true" if complete else "false",
                            "state": json.dumps(state), "tags": json.dumps([{}] * tags),
                            "loader": "true" if loader else "false"}
    if loader:
        head += "\nfunction LOADER_RUN(){\n" + loader_js + "\n}\n"
    return run_node(head + js + GUARD_RUN)


def _guard_run(tpl_text, steps, state="loading", complete=True, tags=0):
    """Run the guard in tpl_text through `steps` and return the snaps. `tags` is the number of
    data-dash elements the document holds (a CDN page has 2, an inline page 0). The guard is the
    page's first inline script; an inline page's dashboard code follows it and is not run here."""
    script = re.search(r"<script>(.*?)</script>", tpl_text, re.S).group(1)
    rc, out, err = _harness_run(script, steps, state, complete, tags)
    if rc != 0:
        sys.exit("ABORT: guard harness failed: %s" % (err or out))
    return json.loads(out.splitlines()[-1])


def _page_run(html, steps, state="complete", complete=True, defer_loader=False):
    """Run every inline script of a page, in document order, through `steps`. The page's own
    data-dash elements are the tags the guard counts before any script runs. Returns (rc, snaps,
    stderr); snaps is [] when a script failed. Use it only on a page with no dashboard code
    inlined (a --cdn page, or a shell), since that code would run against the stub document.
    With defer_loader, the #dash-loader body is not run at page load: it runs on a ["loader"] step,
    so a step can settle a link before the loader makes its script."""
    page = _parse(html)
    bodies = [b for i, b in zip(page.ids, page.bodies) if not (defer_loader and i == "dash-loader")]
    loader_js = "".join(b for i, b in zip(page.ids, page.bodies) if defer_loader and i == "dash-loader")
    if defer_loader and not loader_js:
        return 1, [], "the page holds no #dash-loader script to defer"
    rc, out, err = _harness_run("\n;\n".join(bodies), steps, state, complete,
                                len(_dash_elements(html)), defer_loader, loader_js)
    if rc != 0 or not out:
        return rc or 1, [], err or out
    return 0, json.loads(out.splitlines()[-1]), ""


def _cdn_run(text, steps, state="loading"):
    """The shell or a --cdn page through `steps` with _page_run; a failed harness aborts the run."""
    rc, snaps, err = _page_run(text, steps, state)
    if rc != 0:
        sys.exit("ABORT: guard harness failed: %s" % err)
    return snaps


def _snap(snaps, label):
    return next(s for s in snaps if s["label"] == label)


def _guard_outcome(tpl_text, complete, state):
    """The shell's guard with the code run (window.__dashOK set), so a banner can only mean the
    page was cut short. `now` counts the banners after the script and its zero-delay timers ran;
    `later` counts them after the DOMContentLoaded listener fired and 8 s more passed."""
    snaps = _guard_run(tpl_text, [["code"], ["advance", 0], ["snap", "now"], ["dcl"],
                                  ["advance", 0], ["advance", 8000], ["snap", "later"]],
                       state=state, complete=complete)
    return {"now": len(_snap(snaps, "now")["banners"]), "later": len(_snap(snaps, "later")["banners"])}


def test_guard_fires_in_widget_host():
    """The widget host runs scripts after the page has loaded (readyState "complete"), so a
    DOMContentLoaded listener never fires there and a truncated page showed no warning."""
    listener_only = ('if(document.readyState==="loading")'
                     'document.addEventListener("DOMContentLoaded",start);else start();')
    for name, root in (("procore", PC), ("netsuite", NS)):
        tpl = _asset(root, "dashboard_template.html")
        r = _guard_outcome(tpl, False, "complete")
        check("%s guard: a truncated page warns when the script runs after load" % name,
              r["now"] == 1, r)
        r = _guard_outcome(tpl, True, "complete")
        check("%s guard: a whole page is not warned about" % name, r["later"] == 0, r)
        r = _guard_outcome(tpl, False, "loading")
        check("%s guard: still warns through the event when the page is loading" % name,
              r["now"] == 0 and r["later"] == 1, r)
        check("%s guard: it is the only DOMContentLoaded listener" % name,
              _page_src(root).count("DOMContentLoaded\"") == 1 and listener_only in tpl)
        old = tpl.replace(listener_only, 'document.addEventListener("DOMContentLoaded",start);')
        check("%s guard: the listener-only guard goes red (mutated copy)" % name,
              old != tpl and _guard_outcome(old, False, "complete")["now"] == 0)


def _make_writable(d):
    """Lift a read-only file in a run folder, so the folder can be removed (Windows keeps one)."""
    for dp, _dn, fns in os.walk(d):
        for fn in fns:
            os.chmod(os.path.join(dp, fn), stat.S_IREAD | stat.S_IWRITE)


def _publish_page(root, stem, log, flags=("--inline",), tpl_edit=None, prep=None, peek=None):
    """Publish a log with the shell's assets beside it, with `flags` on the command line. The
    default, --inline, gives the page the banner and guard claims are about: both assets inline.
    flags=() publishes the shell as shipped. `tpl_edit`, when given, rewrites the copy's template
    text before the run. The run's working directory is the copy's own folder,
    so a flag the publish does not know cannot write a file into the repo.
    `prep(d)` runs once the log is in the copy and before the publish; `peek(d)` runs after it and
    before the copy is removed. A caller that needs the folder (a read-only log, the log's bytes
    after the run) passes one and closes over its own result dict.
    Returns the CompletedProcess and the built html, and removes its folder."""
    d = tempfile.mkdtemp(dir=_run_folder())
    try:
        _copy_assets(root, d)
        if tpl_edit is not None:
            tp = os.path.join(d, "dashboard_template.html")
            with open(tp, encoding="utf-8") as f:
                edited = tpl_edit(f.read())
            with open(tp, "w", encoding="utf-8") as f:
                f.write(edited)
            _build_copy(d)
        with open(os.path.join(d, stem), "w", encoding="utf-8") as f:
            json.dump(log, f)
        if prep is not None:
            prep(d)
        out = os.path.join(d, "index.html")
        r = subprocess.run([sys.executable, "-B", os.path.join(d, "publish_dashboard.py")]
                           + list(flags) + [out],
                           capture_output=True, text=True, timeout=60, cwd=d)
        html = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
        if peek is not None:
            peek(d)
        return r, html
    finally:
        _make_writable(d)
        shutil.rmtree(d, ignore_errors=True)


def _data_dash_tags(html):
    """How many elements carry data-dash: 2 on a CDN shell, 0 once publish inlines both."""
    return len(re.findall(r"<\w+\b[^>]*\sdata-dash=", html))


def _pinned(tpl):
    """The shell with its __PIN_ tokens filled, as a pinned workspace copy has them."""
    return (tpl.replace("__PIN_SHA__", "0" * 40)
               .replace("__PIN_CSS_SRI__", "sha384-" + "A" * 64)
               .replace("__PIN_JS_SRI__", "sha384-" + "B" * 64))


INLINE_CODE = [["code"], ["dcl"], ["snap", "load"], ["advance", 1499], ["snap", "1.499 s"],
               ["advance", 1], ["snap", "1.5 s"], ["advance", 60000], ["snap", "61.5 s"]]
INLINE_NOCODE = [["dcl"], ["snap", "load"], ["advance", 1499], ["snap", "1.499 s"],
                 ["advance", 1], ["snap", "1.5 s"], ["advance", 60000], ["snap", "61.5 s"]]
CUT = [["code"], ["dcl"], ["advance", 0], ["snap", "load"], ["advance", 60000], ["snap", "61 s"]]
CDN_ERROR = [["dcl"], ["advance", 0], ["snap", "load"], ["settle", True], ["advance", 0],
             ["snap", "error"], ["advance", 8000], ["snap", "8 s"]]
CDN_BOTH = [["dcl"], ["snap", "load"], ["settle", False], ["settle", False], ["advance", 0],
            ["snap", "both loaded"], ["advance", 8000], ["snap", "8 s"]]
CDN_SLOW = [["dcl"], ["advance", 7999], ["snap", "7.999 s"], ["advance", 1], ["snap", "8 s"],
            ["code"], ["settle", False], ["settle", False], ["advance", 0], ["snap", "code landed"]]
COMPLETE_DIV = '<div id="__complete" hidden></div>'
BANNER_CODE_FAILED = r"dashboard code[^.]*\b(did not run|failed|did not start)"
NETWORK_WORDS = r"cdn|network|could not load|blocked"


def _banner_scenarios(root, log, stem):
    """Every way a page ends up, run through the shell's own guard. Returns the publish result,
    the built inline html, and {scenario: snaps}. A scenario keyed by a tuple is (kind, state or
    form). The inline runs use the page publish built; the CDN runs use the shell, with its two
    data-dash tags counted, placeholder or pinned."""
    r, pub = _publish_page(root, stem, log)
    if r.returncode != 0 or not pub:
        return r, pub, None
    tpl = _asset(root, "dashboard_template.html")
    runs = {}
    for state in ("loading", "complete"):
        runs[("inline-code", state)] = _guard_run(pub, INLINE_CODE, state, True, 0)
        runs[("inline-nocode", state)] = _guard_run(pub, INLINE_NOCODE, state, True, 0)
    runs["cut"] = _guard_run(pub.replace(COMPLETE_DIV, ""), CUT, "loading", False, 0)
    # The CDN runs count the shell's own data-dash tags; the guard's script, created by code,
    # adds its own tag when it carries data-dash, so the page counts both CDN loads.
    for form, text in (("placeholder", tpl), ("pinned", _pinned(tpl))):
        runs[("cdn-error", form)] = _cdn_run(text, CDN_ERROR)
        runs[("cdn-both", form)] = _cdn_run(text, CDN_BOTH)
    runs["cdn-slow"] = _cdn_run(tpl, CDN_SLOW)
    return r, pub, runs


def _own_colours(banner):
    """True when the banner sets its own text and background colour, with no var() and no class,
    so it reads the same in a dark scheme and with no stylesheet loaded."""
    s = banner["style"]
    decl = " ".join([str(s.get("cssText", ""))] + ["%s:%s" % (k, v) for k, v in s.items()
                                                  if k != "cssText"])
    return (re.search(r"(?<![\w-])color\s*:", decl) is not None
            and re.search(r"background(-color)?\s*:", decl) is not None
            and "var(" not in decl and not banner["className"])


def _first_text(banners):
    return banners[0]["text"] if len(banners) == 1 else ""


def test_guard_banners():
    """The guard's banner for each way a page ends up, run on a virtual clock. The timing and
    count claims (section A) hold on the shipped shell. The presentation claims (section B) are
    new: the page body hides under a banner that says the dashboard did not render, the banner
    names no network fault unless the CDN is the cause, and every banner keeps its own colours."""
    for name, root, log, stem in (("procore", PC, _big_procore_log(), "_procore_review_log.json"),
                                  ("netsuite", NS, _big_netsuite_log(), "_netsuite_review_log.json")):
        r, pub, runs = _banner_scenarios(root, log, stem)
        check("%s banners: the inline publish runs" % name, runs is not None,
              (r.stderr or r.stdout)[-200:])
        if runs is None:
            continue
        tpl = _asset(root, "dashboard_template.html")
        check("%s banners: the shell's only written data-dash tag is its stylesheet link" % name,
              [t for t, _ in _dash_elements(tpl)] == ["link"], _dash_elements(tpl))
        check("%s banners: the shell writes no script tag with a src" % name,
              _scripts_with_src(tpl) == [], _scripts_with_src(tpl))
        check("%s banners: the --inline page holds no data-dash tag" % name,
              _data_dash_tags(pub) == 0, _data_dash_tags(pub))
        check("%s banners: the inline page holds its __complete marker once, so it can be cut"
              % name, pub.count(COMPLETE_DIV) == 1, pub.count(COMPLETE_DIV))

        # A. Timing and count. Each no-banner assert first proves its timer was armed.
        for state in ("loading", "complete"):
            s = runs[("inline-code", state)]
            check("%s inline page (%s): the guard armed its 1.5 s timer" % (name, state),
                  1500 in _snap(s, "load")["armed"], _snap(s, "load")["armed"])
            seen = [(x["label"], [b["text"][:60] for b in x["banners"]]) for x in s if x["banners"]]
            check("%s inline page (%s): whole, it draws no banner at any time" % (name, state),
                  not seen, seen[:1])
            s = runs[("inline-nocode", state)]
            before = _snap(s, "1.499 s")["banners"]
            at = _snap(s, "1.5 s")["banners"]
            late = _snap(s, "61.5 s")["banners"]
            check("%s inline page with no __dashOK (%s): one banner at 1.5 s, none before it"
                  % (name, state), not before and len(at) == 1 and len(late) == 1,
                  (len(before), len(at), len(late)))
            check("%s inline page with no __dashOK (%s): the banner says the code did not run"
                  % (name, state), re.search(BANNER_CODE_FAILED, _first_text(at)) is not None,
                  _first_text(at)[:90])
        s = runs["cut"]
        check("%s cut page: one truncation banner at load, still one at 61 s" % name,
              len(_snap(s, "load")["banners"]) == 1 and len(_snap(s, "61 s")["banners"]) == 1
              and "did not render completely" in _first_text(_snap(s, "load")["banners"]),
              _first_text(_snap(s, "load")["banners"])[:90])
        for form in ("placeholder", "pinned"):
            s = runs[("cdn-error", form)]
            check("%s CDN error (%s): the guard armed its 8 s CDN timer" % (name, form),
                  8000 in _snap(s, "load")["armed"], _snap(s, "load")["armed"])
            check("%s CDN error (%s): no banner while the tags load" % (name, form),
                  not _snap(s, "load")["banners"])
            err = _snap(s, "error")["banners"]
            check("%s CDN error (%s): one banner naming cdn.jsdelivr.net, still one at 8 s"
                  % (name, form), len(err) == 1 and "cdn.jsdelivr.net" in _first_text(err)
                  and len(_snap(s, "8 s")["banners"]) == 1, _first_text(err)[:90])
            s = runs[("cdn-both", form)]
            both = _snap(s, "both loaded")["banners"]
            check("%s CDN both loaded, code not run (%s): the guard armed its 8 s CDN timer"
                  % (name, form), 8000 in _snap(s, "load")["armed"])
            check("%s CDN both loaded, code not run (%s): one banner, still one at 8 s"
                  % (name, form), len(both) == 1 and len(_snap(s, "8 s")["banners"]) == 1,
                  len(both))
            cdn_text = _first_text(_snap(runs[("cdn-error", form)], "error")["banners"])
            check("%s CDN both loaded, code not run (%s): the banner is not the CDN banner"
                  % (name, form), _first_text(both) != "" and _first_text(both) != cdn_text,
                  _first_text(both)[:90])
            check("%s CDN both loaded, code not run (%s): the banner names no network fault"
                  % (name, form), _first_text(both) != ""
                  and re.search(NETWORK_WORDS, _first_text(both), re.I) is None,
                  _first_text(both)[:90])
            check("%s CDN both loaded, code not run (%s): the banner says the dashboard code "
                  "failed (pattern %s)" % (name, form, BANNER_CODE_FAILED),
                  re.search(BANNER_CODE_FAILED, _first_text(both)) is not None,
                  _first_text(both)[:90])
        s = runs["cdn-slow"]
        check("%s slow CDN: the guard armed its 8 s CDN timer" % name,
              8000 in _snap(s, "7.999 s")["armed"], _snap(s, "7.999 s")["armed"])
        check("%s slow CDN: no banner at 7.999 s, one at 8 s" % name,
              not _snap(s, "7.999 s")["banners"] and len(_snap(s, "8 s")["banners"]) == 1,
              len(_snap(s, "8 s")["banners"]))
        check("%s slow CDN: the banner clears once the code lands late" % name,
              _snap(s, "code landed")["banners"] == [], len(_snap(s, "code landed")["banners"]))

        # B. Presentation. These are new claims: each banner that says the dashboard did not
        # render hides the page body, and every banner says only what is true.
        hide_wanted = [("inline-nocode", st, "1.5 s") for st in ("loading", "complete")]
        hide_wanted += [("inline-nocode", st, "61.5 s") for st in ("loading", "complete")]
        hide_wanted += [("cdn-error", f, "error") for f in ("placeholder", "pinned")]
        hide_wanted += [("cdn-both", f, "both loaded") for f in ("placeholder", "pinned")]
        hide_wanted += [("cdn-slow", None, "8 s")]
        unhidden = []
        for kind, key, label in hide_wanted:
            s = runs[(kind, key)] if key else runs[kind]
            x = _snap(s, label)
            if x["banners"] and not x["wrapHidden"]:
                unhidden.append("%s %s @%s" % (kind, key or "", label))
        check("%s the CDN and code-failed banners hide the page body (.wrap)" % name,
              not unhidden, unhidden)
        every = []
        for key, s in runs.items():
            for x in s:
                for b in x["banners"]:
                    every.append((key, x["label"], b, x["wrapHidden"]))
        inline_word = [(k, l, b["text"][:80]) for k, l, b, _ in every
                       if re.search(r"\binline\b", b["text"], re.I)]
        check("%s no banner says 'inline'" % name, not inline_word, inline_word[:1])
        claims_empty = [(k, l) for k, l, b, hid in every
                        if "nothing below is drawn" in b["text"] and not hid]
        check("%s a banner that says nothing below is drawn hides the page body" % name,
              not claims_empty, claims_empty[:2])
        bare = [(k, l, b["text"][:60]) for k, l, b, _ in every if not _own_colours(b)]
        check("%s every banner keeps its own colours, with no stylesheet and in a dark scheme"
              % name, not bare, bare[:1])


EARLY_ERROR = [["settle", True], ["dcl"], ["advance", 0], ["snap", "started"],
               ["advance", 7999], ["snap", "7.999 s"]]
EARLY_ERROR_AFTER_START = [["settle", True], ["advance", 0], ["snap", "error"]]
INLINE_LATE = [["dcl"], ["advance", 1500], ["snap", "timeout"], ["code"],
               ["snap", "code landed"], ["advance", 60000], ["snap", "later"]]
# The code's own __dashOK set is checked before either tag reports, so the clear cannot come
# from a load event. The load events follow and must leave the page clear.
CDN_LATE = [["dcl"], ["advance", 8000], ["snap", "timeout"], ["code"], ["snap", "code landed"],
            ["settle", False], ["settle", False], ["advance", 0], ["snap", "loads reported"],
            ["advance", 60000], ["snap", "later"]]


def test_guard_early_error_and_late_code():
    """Two guard paths the banner round left open, on the virtual clock. (3) A CDN tag that
    fails before the guard starts draws its banner when the guard starts, not 8 s later. The
    same error after the guard started is the control: it is at once on either build. (4) A
    banner raised on a timeout is taken down, and .wrap returns, when the code later sets
    __dashOK: an inline page at 1.5 s, a CDN page at 8 s. Nothing raises a banner again."""
    for name, root, log, stem in (("procore", PC, _big_procore_log(), "_procore_review_log.json"),
                                  ("netsuite", NS, _big_netsuite_log(), "_netsuite_review_log.json")):
        r, pub = _publish_page(root, stem, log)
        check("%s late code: the inline publish runs" % name, r.returncode == 0 and pub != "",
              (r.stderr or r.stdout)[-200:])
        if r.returncode != 0 or not pub:
            continue
        tpl = _asset(root, "dashboard_template.html")

        started = _snap(_cdn_run(tpl, EARLY_ERROR), "started")["banners"]
        check("%s early CDN error: the banner is up when the guard starts, not 8 s later" % name,
              len(started) == 1 and "cdn.jsdelivr.net" in _first_text(started),
              [b["text"][:90] for b in started])
        after = _snap(_cdn_run(tpl, EARLY_ERROR_AFTER_START, "complete"), "error")
        check("%s early CDN error, control: the same error after the guard started is at once"
              % name, len(after["banners"]) == 1 and "cdn.jsdelivr.net" in _first_text(after["banners"]),
              [b["text"][:90] for b in after["banners"]])

        late = _guard_run(pub, INLINE_LATE, "loading", True, 0)
        armed = _snap(late, "timeout")["armed"]
        check("%s inline timeout: the guard armed its 1.5 s timer" % name, 1500 in armed, armed)
        check("%s inline timeout: one banner at 1.5 s, and it hides .wrap" % name,
              len(_snap(late, "timeout")["banners"]) == 1 and _snap(late, "timeout")["wrapHidden"],
              (len(_snap(late, "timeout")["banners"]), _snap(late, "timeout")["wrapHidden"]))
        check("%s inline timeout: the banner clears when the code later sets __dashOK" % name,
              _snap(late, "code landed")["banners"] == [],
              [b["text"][:60] for b in _snap(late, "code landed")["banners"]])
        check("%s inline timeout: .wrap returns when the code lands" % name,
              not _snap(late, "code landed")["wrapHidden"])
        check("%s inline timeout: nothing raises a banner again after the code lands" % name,
              _snap(late, "later")["banners"] == [], len(_snap(late, "later")["banners"]))

        late = _cdn_run(tpl, CDN_LATE)
        armed = _snap(late, "timeout")["armed"]
        check("%s CDN timeout: the guard armed its 8 s CDN timer" % name, 8000 in armed, armed)
        check("%s CDN timeout: one banner at 8 s, and it hides .wrap" % name,
              len(_snap(late, "timeout")["banners"]) == 1 and _snap(late, "timeout")["wrapHidden"],
              (len(_snap(late, "timeout")["banners"]), _snap(late, "timeout")["wrapHidden"]))
        check("%s CDN timeout: the banner clears when the late code lands" % name,
              _snap(late, "code landed")["banners"] == [],
              [b["text"][:60] for b in _snap(late, "code landed")["banners"]])
        check("%s CDN timeout: .wrap returns when the late code lands" % name,
              not _snap(late, "code landed")["wrapHidden"])
        check("%s CDN timeout: nothing raises a banner again after the code lands" % name,
              _snap(late, "later")["banners"] == [], len(_snap(late, "later")["banners"]))


def test_shell_needs_dashboard_js():
    """shared_blocks' verdict check fails a shell (a template that names its asset tags with
    data-dash=) with no dashboard.js beside it: the shell then holds no page code, so its
    verdict branches cannot be checked. Driven on fixture plugins, through the function
    main() runs. Controls: a shell with its dashboard.js, and a template with no data-dash
    tag, which is not a shell, both stay silent."""
    sys.path.insert(0, os.path.join(REPO, "scripts"))
    import shared_blocks as sb
    root = tempfile.mkdtemp(dir=_run_folder())
    old = sb.PLUGINS
    try:
        def problems_for(case, shell, with_js):
            assets = os.path.join(root, case, "p", "skills", "s", "assets")
            os.makedirs(assets)
            with open(os.path.join(assets, "publish_dashboard.py"), "w", encoding="utf-8") as f:
                f.write('VERDICTS = ("clear", "flagged")\n')
            with open(os.path.join(assets, "dashboard_template.html"), "w", encoding="utf-8") as f:
                f.write('<link rel="stylesheet" data-dash="css" href="x.css">\n' if shell
                        else "<p>static page</p>\n")
            if with_js:
                with open(os.path.join(assets, "dashboard.js"), "w", encoding="utf-8") as f:
                    f.write("window.__dashOK = true;\n")
            sb.PLUGINS = os.path.join(root, case)
            return sb.check_verdict_vocabulary()

        missing = problems_for("missing", shell=True, with_js=False)
        check("shell with no dashboard.js beside it: the shared-blocks check names the file",
              any("dashboard.js is missing" in p for p in missing), missing)
        present = problems_for("present", shell=True, with_js=True)
        check("shell with its dashboard.js: the shared-blocks check is silent", present == [],
              present)
        static = problems_for("static", shell=False, with_js=False)
        check("template with no data-dash tag is not a shell: the check stays silent",
              static == [], static)
    finally:
        sb.PLUGINS = old
        shutil.rmtree(root, ignore_errors=True)


def _build_module():
    """scripts/build_page.py loaded as a module. Its strip functions and ASSET_TAG are the ones the
    build embeds in every shipped page, so a case that reads them reads what ships."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_page_under_test", BUILD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------ 28. a pinned shell publishes its CDN tags
_EMPTY_PROCORE = {"lastCompletedRun": "2026-11-11", "lastRunTime": "2026-11-11 09:00",
                  "suppressed": 0, "config": {"company": "0", "icrToolId": "0"}, "items": {}}
_EMPTY_NETSUITE = {"lastCompletedRun": "2026-11-11", "lastRunTime": "2026-11-11 09:00",
                   "config": {"me": "0", "tool": "0", "account": "0"}, "items": {}}


def _asset_lines(root, bp):
    """Every stylesheet and script line at least 60 characters long, as the build inlines it: each
    asset stripped by its own language's strip in build_page, so the test reads what ships."""
    lines = []
    for f, strip in (("dashboard.css", bp.strip_css), ("dashboard.js", bp.strip_js)):
        body = strip(_asset(root, f))
        lines += [l for l in body.split("\n") if len(l.strip()) >= 60]
    return lines


def _pinned_url(root):
    """The commit-pinned jsDelivr URL of this plugin's dashboard.js, as a regex: the form every pin
    takes. The commit is any 40-hex sha; the value is the pin checker's job, not this test's."""
    rel = os.path.relpath(os.path.join(root, "assets", "dashboard.js"), REPO).replace(os.sep, "/")
    return re.compile(r"https://cdn\.jsdelivr\.net/gh/ssemwal-cdc/claude-sharables@[0-9a-f]{40}/"
                      + re.escape(rel) + r"\Z")


def _load_publish(root, tag):
    import importlib.util
    spec = importlib.util.spec_from_file_location("pd_" + tag,
                                                  os.path.join(root, "assets/publish_dashboard.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _is_pinned_cdn_tag(tag):
    return (re.search(r"https://cdn\.jsdelivr\.net/gh/[^/]+/[^@]+@[0-9a-f]{40}/", tag) is not None
            and 'integrity="sha384-' in tag and 'crossorigin="anonymous"' in tag)


def _is_pinned_link(attrs):
    """A stylesheet link at a commit-pinned jsDelivr URL, with its sha384 integrity and crossorigin."""
    return (re.fullmatch(r"https://cdn\.jsdelivr\.net/gh/[^/]+/[^@]+@[0-9a-f]{40}/\S+",
                         attrs.get("href", "")) is not None
            and attrs.get("integrity", "").startswith("sha384-")
            and attrs.get("crossorigin") == "anonymous")


def _loader_pinned(root, body):
    """A loader body that creates dashboard.js by code, read by the pin check's own reader,
    shared_blocks._loader_parts: one src, which is the commit-pinned dashboard.js URL, one sha384
    integrity, and crossOrigin "anonymous" set in the code."""
    import shared_blocks as sb
    parts = sb._loader_parts(body)
    if parts is None or parts[3]:
        return False
    srcs, sris, anon, _loose = parts
    return (len(srcs) == 1 and _pinned_url(root).fullmatch(srcs[0][0]) is not None
            and len(sris) == 1 and sris[0][0].startswith("sha384-") and anon == 1)


def _tags_pinned(root, tags):
    """The shell's two asset tags, checked by kind. The stylesheet link is a tag: a pinned CDN tag
    with integrity and crossorigin. The loader is an inline script that creates dashboard.js by
    code, so its body is read by the pin check's reader, which finds crossOrigin set in the code,
    not as an attribute."""
    links = [t for t in tags if t.startswith("<link")]
    loaders = [t for t in tags if t.startswith("<script")]
    if len(tags) != 2 or len(links) != 1 or len(loaders) != 1:
        return False
    body = re.search(r">(.*)</script>\Z", loaders[0], re.S)
    return (_is_pinned_cdn_tag(links[0]) and body is not None
            and _loader_pinned(root, body.group(1)))


def _shipped_cases():
    """The two shipped shells: (name, plugin root, log file, a full-size log, an empty log)."""
    return (("procore", PC, "_procore_review_log.json", _big_procore_log(), _EMPTY_PROCORE),
            ("netsuite", NS, "_netsuite_review_log.json", _big_netsuite_log(), _EMPTY_NETSUITE))


def _pinned_shell_tags(name, root, bp):
    """The scope every shipped-shell case checks first: the shell's two asset tags are pinned, so
    each names a commit and holds no __PIN_ token. The shell writes one data-dash tag, its
    stylesheet link, and no __PIN_ token appears anywhere in the shell. The dashboard script is not
    written; the guard creates it (case 35). Returns the tags, or None when the scope fails."""
    shell = _asset(root, "dashboard_template.html")
    shell_tags = bp.ASSET_TAG.findall(shell)
    pinned = len(shell_tags) == 2 and all("__PIN_" not in t for t in shell_tags)
    check("%s pinned shell: the shipped shell's two asset tags carry no __PIN_ token" % name,
          pinned, shell_tags)
    written = [t for t, _ in _dash_elements(shell)]
    only_link = written == ["link"]
    check("%s pinned shell: the shell's only written asset tag is its stylesheet link" % name,
          only_link, written)
    check("%s pinned shell: no __PIN_ token appears anywhere in the shell" % name,
          "__PIN_" not in shell)
    return shell_tags if pinned and only_link and "__PIN_" not in shell else None


def test_default_publish_inlines_shell():
    """With no flag, a pinned shipped shell publishes its stylesheet and script inline: the page has
    no data-dash tag and names no CDN URL, and every code line of the two assets is in the page.
    --inline publishes the same page byte for byte. Runs at an empty and a full-size queue.

    The guard's banner text names the bare host cdn.jsdelivr.net, so the URL check matches the
    scheme and the host together, never the host alone."""
    bp = _build_module()
    for name, root, stem, full, empty in _shipped_cases():
        pub = _load_publish(root, "def_" + name)
        if _pinned_shell_tags(name, root, bp) is None:
            continue
        lines = _asset_lines(root, bp)
        check("%s default publish: the assets have code lines to look for" % name, len(lines) > 0)
        for size, log in (("empty", empty), ("full", full)):
            r, html = _publish_page(root, stem, log, flags=())
            check("%s default publish (%s): runs with no flag" % (name, size),
                  r.returncode == 0 and html != "", (r.stderr or r.stdout)[-200:])
            if r.returncode != 0 or not html:
                continue
            tags = _data_dash_tags(html)
            check("%s default publish (%s): the page has no data-dash tag" % (name, size),
                  tags == 0, "%d data-dash tag(s)" % tags)
            cdn = re.findall(r"https?://cdn\.jsdelivr\.net/\S*", html)
            check("%s default publish (%s): the page names no CDN URL" % (name, size),
                  not cdn, cdn[:1])
            missing = [l for l in lines if l not in html]
            check("%s default publish (%s): every code line of the stylesheet and script is inline"
                  % (name, size), not missing, [l[:60] for l in missing][:1])
            r2, inl = _publish_page(root, stem, log, flags=("--inline",))
            check("%s --inline (%s): publish runs" % (name, size),
                  r2.returncode == 0 and inl != "", (r2.stderr or r2.stdout)[-200:])
            check("%s --inline (%s): the page is the default page, byte for byte" % (name, size),
                  inl == html, (len(inl), len(html)))


def test_pinned_shell_publishes_cdn_tags():
    """With --cdn, a pinned shell carries exactly its two pinned CDN tags and no asset bytes, at an
    empty and a full-size queue. The --inline page of the same shell is the control: it carries no
    data-dash tag and holds the code's own lines.
    With --cdn, a pinned shell writes exactly its one pinned stylesheet link and no script tag, and
    no asset bytes. The script is created by code (case 35)."""
    bp = _build_module()
    for name, root, stem, full, empty in _shipped_cases():
        pub = _load_publish(root, "pin_" + name)
        shell_tags = _pinned_shell_tags(name, root, bp)
        if shell_tags is None:
            continue
        shell_links = [a for _, a in _dash_elements(_asset(root, "dashboard_template.html"))]
        lines = _asset_lines(root, bp)
        check("%s pinned shell: the assets have code lines to look for" % name, len(lines) > 0)
        for size, log in (("empty", empty), ("full", full)):
            r, html = _publish_page(root, stem, log, flags=("--cdn",))
            check("%s pinned shell (%s): publish with --cdn runs" % (name, size),
                  r.returncode == 0 and html != "", (r.stderr or r.stdout)[-200:])
            if r.returncode != 0 or not html:
                continue
            page_tags = bp.ASSET_TAG.findall(html)
            check("%s pinned shell (%s): the page carries exactly the shell's two tags"
                  % (name, size), page_tags == shell_tags, page_tags)
            check("%s pinned shell (%s): each tag is a pinned CDN tag with integrity and crossorigin"
                  % (name, size), _tags_pinned(root, page_tags), page_tags)
            page = _dash_elements(html)
            check("%s pinned shell (%s): the page writes exactly one data-dash tag, the stylesheet link"
                  % (name, size), [t for t, _ in page] == ["link"], [t for t, _ in page])
            check("%s pinned shell (%s): the link is the shell's own link, unchanged" % (name, size),
                  [a for _, a in page] == shell_links, [a for _, a in page])
            check("%s pinned shell (%s): the link is pinned, with integrity and crossorigin"
                  % (name, size), len(page) == 1 and _is_pinned_link(page[0][1]), page)
            check("%s pinned shell (%s): no script names a src, so no dashboard.js tag is written"
                  % (name, size), _scripts_with_src(html) == [], _scripts_with_src(html)[:1])
            check("%s pinned shell (%s): no <style> element is inlined" % (name, size),
                  "<style" not in html)
            check("%s pinned shell (%s): no stylesheet or script line is inlined" % (name, size),
                  not [l for l in lines if l in html], [l[:60] for l in lines if l in html][:1])
            # Control, the same shell with --inline: the tags are gone and the code is there.
            _, inl = _publish_page(root, stem, log)
            check("%s pinned shell (%s), --inline control: the page has no data-dash tag"
                  % (name, size), _data_dash_tags(inl) == 0, _data_dash_tags(inl))
            check("%s pinned shell (%s), --inline control: the page holds the code's lines"
                  % (name, size), any(l in inl for l in lines))


def test_cdn_script_created_by_code():
    """Contract 30: a --cdn page's guard creates the dashboard script by code and attaches it. The
    script's src is the commit-pinned dashboard.js URL, its integrity is a sha384 of 64 base64
    characters, and its crossOrigin is anonymous, as a property or an attribute. Read in the
    harness at the widget's own state (readyState complete), after the zero-delay timers run."""
    for name, root, stem, full, empty in _shipped_cases():
        want = _pinned_url(root)
        for size, log in (("empty", empty), ("full", full)):
            r, html = _publish_page(root, stem, log, flags=("--cdn",))
            if r.returncode != 0 or not html:
                check("%s CDN page (%s): publish with --cdn runs" % (name, size), False,
                      (r.stderr or r.stdout)[-200:])
                continue
            rc, snaps, err = _page_run(html, [["advance", 0], ["snap", "load"]])
            if rc != 0 or not snaps:
                check("%s CDN page (%s): the page's scripts run in the harness" % (name, size),
                      False, err[-200:])
                continue
            made = _snap(snaps, "load")["created"]
            check("%s CDN page (%s): the guard creates one script by code and attaches it"
                  % (name, size), len(made) == 1, len(made))
            if len(made) != 1:
                continue
            e = made[0]
            check("%s CDN page (%s): the created script's src is the pinned dashboard.js URL"
                  % (name, size), want.match(e["src"] or "") is not None, e["src"])
            check("%s CDN page (%s): its integrity is sha384 of 64 base64 characters"
                  % (name, size), re.fullmatch(r"sha384-[A-Za-z0-9+/]{64}", e["integrity"] or "")
                  is not None, e["integrity"])
            check("%s CDN page (%s): its crossOrigin is anonymous" % (name, size),
                  e["crossOrigin"] == "anonymous", e["crossOrigin"])


def test_cdn_script_error_shows_cdn_banner():
    """Contract 31, error path: when the script the guard created fails, its error event draws one
    CDN banner that names cdn.jsdelivr.net and hides .wrap. The banner is still the one banner at
    the 8 s mark."""
    steps = [["advance", 0], ["snap", "load"], ["fire", "error"], ["advance", 0], ["snap", "error"],
             ["advance", 8000], ["snap", "8 s"]]
    for name, root, stem, full, empty in _shipped_cases():
        for size, log in (("empty", empty), ("full", full)):
            r, html = _publish_page(root, stem, log, flags=("--cdn",))
            if r.returncode != 0 or not html:
                check("%s CDN page, script error (%s): publish with --cdn runs" % (name, size),
                      False, (r.stderr or r.stdout)[-200:])
                continue
            rc, snaps, err = _page_run(html, steps)
            if rc != 0 or not snaps:
                check("%s CDN page, script error (%s): the page's scripts run in the harness"
                      % (name, size), False, err[-200:])
                continue
            made = _snap(snaps, "load")["created"]
            check("%s CDN page, script error (%s): the guard creates the script whose error it handles"
                  % (name, size), len(made) == 1, len(made))
            if len(made) != 1:
                continue
            err_snap = _snap(snaps, "error")
            check("%s CDN page, script error (%s): one banner names cdn.jsdelivr.net"
                  % (name, size), len(err_snap["banners"]) == 1
                  and "cdn.jsdelivr.net" in _first_text(err_snap["banners"]),
                  [b["text"][:90] for b in err_snap["banners"]])
            check("%s CDN page, script error (%s): the banner hides the page body (.wrap)"
                  % (name, size), bool(err_snap["banners"]) and err_snap["wrapHidden"],
                  err_snap["wrapHidden"])
            check("%s CDN page, script error (%s): still one banner at 8 s" % (name, size),
                  len(_snap(snaps, "8 s")["banners"]) == 1, len(_snap(snaps, "8 s")["banners"]))


def test_cdn_script_unreported_shows_cdn_banner():
    """Contract 31, wait path: a created script that never reports, with window.__dashOK still
    unset, draws the CDN banner at the guard's 8 s CDN wait and not before, and hides .wrap.
    The timeout itself also holds on the old page; the red here is the missing script."""
    steps = [["advance", 0], ["snap", "load"], ["advance", 7999], ["snap", "7.999 s"],
             ["advance", 1], ["snap", "8 s"]]
    for name, root, stem, full, empty in _shipped_cases():
        for size, log in (("empty", empty), ("full", full)):
            r, html = _publish_page(root, stem, log, flags=("--cdn",))
            if r.returncode != 0 or not html:
                check("%s CDN page, no report (%s): publish with --cdn runs" % (name, size),
                      False, (r.stderr or r.stdout)[-200:])
                continue
            rc, snaps, err = _page_run(html, steps)
            if rc != 0 or not snaps:
                check("%s CDN page, no report (%s): the page's scripts run in the harness"
                      % (name, size), False, err[-200:])
                continue
            made = _snap(snaps, "load")["created"]
            check("%s CDN page, no report (%s): the guard creates the script it waits on"
                  % (name, size), len(made) == 1, len(made))
            if len(made) != 1:
                continue
            check("%s CDN page, no report (%s): no banner before the 8 s wait ends" % (name, size),
                  not _snap(snaps, "7.999 s")["banners"],
                  [b["text"][:60] for b in _snap(snaps, "7.999 s")["banners"]])
            at = _snap(snaps, "8 s")
            check("%s CDN page, no report (%s): at 8 s one banner names cdn.jsdelivr.net and hides .wrap"
                  % (name, size), len(at["banners"]) == 1 and "cdn.jsdelivr.net" in _first_text(at["banners"])
                  and at["wrapHidden"], [b["text"][:90] for b in at["banners"]])


# The guard counts #dash-loader as one pending load until the script the loader makes joins the
# [data-dash] set. The loader is held back (defer_loader) and runs on its own step. In the first
# and last cases the link settles before the loader runs, as a stylesheet does.
LOADER_THEN = [["settle", False], ["dcl"], ["advance", 0], ["snap", "started"], ["loader"],
               ["advance", 0], ["snap", "loader"], ["code"], ["fire", "load"], ["advance", 0],
               ["snap", "code"], ["advance", 8000], ["snap", "8 s"]]
LOADER_FIRST = [["loader"], ["settle", False], ["dcl"], ["advance", 0], ["snap", "started"],
                ["code"], ["fire", "load"], ["advance", 0], ["snap", "code"],
                ["advance", 8000], ["snap", "8 s"]]
LOADER_NEVER = [["settle", False], ["advance", 0], ["snap", "start"], ["advance", 7999],
                ["snap", "7.999 s"], ["advance", 1], ["snap", "8 s"]]
LOADER_LATE = [["settle", False], ["advance", 8000], ["snap", "8 s"], ["loader"], ["code"],
               ["fire", "load"], ["advance", 0], ["snap", "code landed"], ["advance", 8000],
               ["snap", "later"]]


def _held_snaps(label, html, steps, state):
    """The page's scripts with the loader held back, through steps, in the widget's state or the
    loading one. Returns the snaps, or None after a check that names the harness failure."""
    rc, snaps, err = _page_run(html, steps, state, True, defer_loader=True)
    if rc != 0 or not snaps:
        check("%s: the page's scripts run in the harness, loader held back" % label, False, err[-200:])
        return None
    return snaps


def _banner_names(snap):
    return [b["text"][:60] for b in snap["banners"]]


def test_guard_waits_for_loader():
    """The guard waits for the loader's script, at each shipped shell's empty and full-size queue.
    Link first: the link settles before the guard starts and the loader has made no script, so no
    banner shows until the loader's script reports (red on the old code, which counts the link alone
    and shows the code banner at once). Loader first, the control: the script exists before the link
    settles, and no banner shows (green on the old code). Loader never: the 8 s wait draws the CDN
    banner (red on the old code, which draws the code banner at once). Loader late: the banner the
    8 s wait drew clears when the code sets __dashOK (green on the old code too)."""
    for name, root, stem, full, empty in _shipped_cases():
        for size, log in (("empty", empty), ("full", full)):
            label = "%s loader page (%s)" % (name, size)
            r, html = _publish_page(root, stem, log, flags=("--cdn",))
            if r.returncode != 0 or not html:
                check("%s: publish with --cdn runs" % label, False, (r.stderr or r.stdout)[-200:])
                continue
            written = [t for t, _ in _dash_elements(html)]
            check("%s: the page holds #dash-loader and writes only its stylesheet link" % label,
                  "dash-loader" in _parse(html).ids and written == ["link"], written)

            snaps = _held_snaps("%s, link first" % label, html, LOADER_THEN, "loading")
            if snaps:
                check("%s, link first: the loader has made no script when the guard starts" % label,
                      _snap(snaps, "started")["created"] == [], _snap(snaps, "started")["created"])
                for mark in ("started", "loader", "code", "8 s"):
                    check("%s, link first: no banner at %s" % (label, mark),
                          not _snap(snaps, mark)["banners"], _banner_names(_snap(snaps, mark)))

            snaps = _held_snaps("%s, loader first" % label, html, LOADER_FIRST, "loading")
            if snaps:
                check("%s, loader first (control): its script is made before the link settles" % label,
                      len(_snap(snaps, "started")["created"]) == 1, len(_snap(snaps, "started")["created"]))
                for mark in ("started", "code", "8 s"):
                    check("%s, loader first (control): no banner at %s" % (label, mark),
                          not _snap(snaps, mark)["banners"], _banner_names(_snap(snaps, mark)))

            snaps = _held_snaps("%s, loader never runs" % label, html, LOADER_NEVER, "complete")
            if snaps:
                check("%s, loader never runs: the loader has made no script by 8 s" % label,
                      _snap(snaps, "8 s")["created"] == [], _snap(snaps, "8 s")["created"])
                early = _banner_names(_snap(snaps, "start")) + _banner_names(_snap(snaps, "7.999 s"))
                check("%s, loader never runs: no banner before the 8 s wait ends" % label,
                      not early, early)
                at = _snap(snaps, "8 s")
                check("%s, loader never runs: at 8 s one banner names cdn.jsdelivr.net and hides .wrap"
                      % label, len(at["banners"]) == 1 and "cdn.jsdelivr.net" in _first_text(at["banners"])
                      and at["wrapHidden"], _banner_names(at))

            snaps = _held_snaps("%s, loader late" % label, html, LOADER_LATE, "complete")
            if snaps:
                at = _snap(snaps, "8 s")
                check("%s, loader late: at 8 s the loader has made no script" % label,
                      at["created"] == [], at["created"])
                check("%s, loader late: at 8 s one banner names cdn.jsdelivr.net and hides .wrap" % label,
                      len(at["banners"]) == 1 and "cdn.jsdelivr.net" in _first_text(at["banners"])
                      and at["wrapHidden"], _banner_names(at))
                done = _snap(snaps, "code landed")
                check("%s, loader late: the banner clears when __dashOK is set" % label,
                      not done["banners"] and not done["wrapHidden"], _banner_names(done))
                check("%s, loader late: nothing raises a banner again" % label,
                      not _snap(snaps, "later")["banners"], _banner_names(_snap(snaps, "later")))


def test_default_publish_creates_no_script():
    """Contract 32, control: the default publish (no flag) has no code that creates a script, so
    it names no pinned dashboard.js URL in a script either. Green on the old code; it holds the
    default page unchanged. The default page is not run here: its inlined dashboard code would run
    against the stub document."""
    for name, root, stem, full, empty in _shipped_cases():
        for size, log in (("empty", empty), ("full", full)):
            r, html = _publish_page(root, stem, log, flags=())
            if r.returncode != 0 or not html:
                check("%s default publish (%s): publish runs with no flag" % (name, size), False,
                      (r.stderr or r.stdout)[-200:])
                continue
            made = re.findall(r"createElement\(\s*[\"']script[\"']\s*\)", html)
            check("%s default publish (%s): no code in the page creates a script" % (name, size),
                  not made, len(made))
            check("%s default publish (%s): the page names no dashboard.js CDN URL" % (name, size),
                  re.search(r"https://cdn\.jsdelivr\.net/gh/\S*dashboard\.js", html) is None)


def test_cdn_page_inline_scripts_run():
    """Control for the harness: the --cdn page's inline scripts, the guard and the data block, run
    with no error at each size, and the page's data-dash tags are the link alone. Green on the old
    code. It shows the runner reads a --cdn page before any new claim rests on it."""
    for name, root, stem, full, empty in _shipped_cases():
        for size, log in (("empty", empty), ("full", full)):
            r, html = _publish_page(root, stem, log, flags=("--cdn",))
            if r.returncode != 0 or not html:
                check("%s CDN page control (%s): publish with --cdn runs" % (name, size), False,
                      (r.stderr or r.stdout)[-200:])
                continue
            rc, snaps, err = _page_run(html, [["advance", 0], ["snap", "load"]])
            check("%s CDN page control (%s): every inline script runs in the harness with no error"
                  % (name, size), rc == 0 and len(snaps) == 1, err[-200:])


def test_published_page_has_no_comments():
    """The published page carries no comment but the two data sentinels. What the strip keeps
    inside a string is checked by test_build_keeps_strings_and_refuses_unsafe_sources."""
    for name, root, log, stem in (("procore", PC, _big_procore_log(), "_procore_review_log.json"),
                                  ("netsuite", NS, _big_netsuite_log(), "_netsuite_review_log.json")):
        r, html = _publish_page(root, stem, log)
        check("%s comments: publish runs" % name, r.returncode == 0, (r.stderr or r.stdout)[-200:])
        rest = re.sub(r"(/\*__REVIEW_DATA__\*/).*?(/\*__END__\*/)", r"\1\2", html, flags=re.S)
        check("%s comments: only the two data sentinels remain" % name,
              re.findall(r"/\*.*?\*/", rest, re.S) == ["/*__REVIEW_DATA__*/", "/*__END__*/"],
              re.findall(r"/\*.*?\*/", rest, re.S)[:3])
        check("%s comments: no HTML comment" % name, "<!--" not in rest)
        lines = rest.split("\n")
        check("%s comments: no comment-only line" % name,
              not [l for l in lines if l.lstrip().startswith(("//", "/*", "*/"))])
        eol = [l.strip()[:70] for l in lines if re.search(r"(?<=[\s;{},)])//\s", l)]
        check("%s comments: no end-of-line // comment" % name, not eol, eol[:2])


def test_temp_run_folder_sweep():
    """test-temp-standard: the sweep removes a sibling run folder older than a day, keeps a
    newer one, and keeps this run's own folder however old it is. The clock is an argument."""
    now = 1800000000
    root = tempfile.mkdtemp(dir=_run_folder())
    try:
        old = os.path.join(root, "101-%s" % uuid.uuid4())
        new = os.path.join(root, "102-%s" % uuid.uuid4())
        mine = os.path.join(root, "103-%s" % uuid.uuid4())
        for p, age in ((old, 2 * DAY), (new, 3600), (mine, 2 * DAY)):
            os.makedirs(p)
            os.utime(p, (now - age, now - age))
        _sweep_old_runs(root, os.path.basename(mine), now)
        check("temp sweep: a sibling run folder older than a day is removed", not os.path.exists(old))
        check("temp sweep: a sibling run folder newer than a day is kept", os.path.exists(new))
        check("temp sweep: this run's own folder is kept, however old", os.path.exists(mine))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_dead_fallback_gone():
    """No artifact-host clipboard fallback: say() sends the prompt or does nothing."""
    for name, root in (("procore", PC), ("netsuite", NS)):
        page = _page_src(root)
        gone = [w for w in ("handoff", "recopy", "closeHandoff", "cowork", "execCommand") if w in page]
        check("%s: no handoff/cowork fallback in the page" % name, not gone, gone)
        if shutil.which("node"):
            # The shell's guard defines its own say(); the page's say() is the one in the script.
            body = extract_fn(_asset(root, "dashboard.js"), "say")
            rc, out, err = run_node("var sent=[], window={};\n" + body + """
say("x"); window.sendPrompt = function(t){ sent.push(t); }; say("y");
console.log(JSON.stringify(sent));""")
            check("%s: say() is silent without sendPrompt and sends with it" % name,
                  rc == 0 and out == '["y"]', err or out)
        skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
        check("%s SKILL.md: no clipboard-handoff text" % name,
              "clipboard handoff" not in skill and "fallback, not a plan" not in skill)


def test_detail_cap():
    """A long `detail` is cut at publish, flagged `dcut`, and one click on the row asks the
    chat for the full text. Short detail and skipped rows are unchanged."""
    long_detail = " ".join("word%03d" % n for n in range(120))
    short_detail = "A short paragraph of reasoning."
    log_items = {
        "1": dict(_base(itemId="1", docNo="#LONG"), detail=long_detail),
        "2": dict(_base(itemId="2", docNo="#SHORT"), detail=short_detail),
        "3": dict(_base(itemId="3", docNo="#SKIP"), verdict="skipped", detail=long_detail),
        "4": dict(_base(itemId="4", docNo="#TIED"), verdict="tied", detail=long_detail),
        "5": dict(_base(itemId="5", docNo="#UNG"), verdict="ungated", detail=long_detail),
    }
    d = tempfile.mkdtemp()
    try:
        r, out = _publish_log(d, log_items)
        check("detail cap: procore publish runs", r.returncode == 0, (r.stderr or r.stdout)[-200:])
        blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", open(out, encoding="utf-8").read(), re.S)
        by = {i["doc"]: i for i in json.loads(blob.group(1))["items"]}
        lg, sh, sk = by["#LONG"], by["#SHORT"], by["#SKIP"]
        check("detail cap: a long detail is cut to 240 characters or fewer, plus the ellipsis",
              len(lg["detail"]) <= 241 and lg["detail"].endswith("…")
              and long_detail.startswith(lg["detail"][:-1].rstrip()), len(lg["detail"]))
        check("detail cap: a cut row is flagged dcut", lg.get("dcut") == 1)
        check("detail cap: a short detail is whole and unflagged",
              sh["detail"] == short_detail and "dcut" not in sh)
        check("detail cap: a skipped row stays compact", "detail" not in sk and "dcut" not in sk)
        check("detail cap: tied and ungated rows keep their whole detail",
              by["#TIED"]["detail"] == long_detail and "dcut" not in by["#TIED"]
              and by["#UNG"]["detail"] == long_detail and "dcut" not in by["#UNG"])
        if shutil.which("node"):
            tpl = os.path.join(PC, "assets/dashboard_template.html")
            row = render_item_row(tpl, lg)
            check("detail cap: procore row shows the Full detail control for a cut row",
                  "fullDetail(" in row and "Full detail" in row, row[-300:])
            check("detail cap: procore row shows none for an uncut row",
                  "Full detail" not in render_item_row(tpl, sh))
            src = _asset(PC, "dashboard.js")
            fns = "\n".join(extract_fn(src, n) for n in ("byId", "say", "fullDetail"))
            rc, o, err = run_node("var REVIEW={items:" + json.dumps([lg]) + "};var sent=[];\n"
                                  "window={sendPrompt:function(t){sent.push(t)}};\n" + fns +
                                  "\nfullDetail(" + json.dumps(lg["id"]) + ");console.log(JSON.stringify(sent));")
            sent = json.loads(o)[0] if rc == 0 and o else ""
            check("detail cap: procore Full detail sends a read-only prompt naming the item",
                  "#LONG" in sent and "Read-only" in sent, err or o)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    nitems = {"7": dict(_nsrp_bill("BILL-LONG"), detail=long_detail),
              "8": dict(_nsrp_bill("BILL-SHORT"), detail=short_detail),
              "9": dict(_nsrp_bill("BILL-HIST"), verdict="history-open", detail=long_detail,
                           poWarning="Billed ahead of vendor history")}
    rc, o, err, html = _nsrp_publish(nitems)
    check("detail cap: netsuite publish runs", rc == 0, (err or o)[-200:])
    blob = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", html, re.S)
    by = {i["doc"]: i for i in json.loads(blob.group(1))["items"]}
    check("detail cap: netsuite history-open row keeps its whole detail",
          by["BILL-HIST"]["detail"] == long_detail and "dcut" not in by["BILL-HIST"])
    lg, sh = by["BILL-LONG"], by["BILL-SHORT"]
    check("detail cap: netsuite long detail is cut and flagged",
          len(lg["detail"]) <= 241 and lg.get("dcut") == 1, len(lg["detail"]))
    check("detail cap: netsuite short detail is whole and unflagged",
          sh["detail"] == short_detail and "dcut" not in sh)
    if shutil.which("node"):
        tpl = os.path.join(NS, "assets/dashboard_template.html")
        fns = ("esc", "money", "recUrl", "parseNsDate", "ageDaysRaw", "ageDays",
               "poLine", "classify", "itemRow")
        row = render_item_row(tpl, lg, fn_names=fns, call="itemRow(%s, classify(%s))"
                              % (json.dumps(lg), json.dumps(lg)))
        check("detail cap: netsuite row shows the Full detail control for a cut row",
              "fullDetail(" in row and "Full detail" in row, row[-300:])
        row = render_item_row(tpl, sh, fn_names=fns, call="itemRow(%s, classify(%s))"
                              % (json.dumps(sh), json.dumps(sh)))
        check("detail cap: netsuite row shows none for an uncut row", "Full detail" not in row)
        src = _asset(NS, "dashboard.js")
        body = "\n".join(extract_fn(src, n) for n in ("say", "fullDetail"))
        rc, o, err = run_node("var REVIEW={items:" + json.dumps([lg]) + "};var sent=[];\n"
                              "window={sendPrompt:function(t){sent.push(t)}};\n" + body +
                              "\nfullDetail(" + json.dumps(lg.get("key", lg["id"])) +
                              ");console.log(JSON.stringify(sent));")
        sent = json.loads(o)[0] if rc == 0 and o else ""
        check("detail cap: netsuite Full detail sends a read-only prompt naming the item",
              "BILL-LONG" in sent and "Read-only" in sent, err or o)


# ------------------------------------- 30. item history labels (both dashboards, owner 2026-11-30)
# Each row says how it stands against the last review: New, Changed (with what changed),
# "<Verdict> since <date> · N days" for a waiting verdict held over two or more reviews, or
# "Unchanged since last review". Each published row carries `hist` {k, was, since, atLeast}.
# Fields the contract names: verdictSince, prevVerdict, prevAmount, changed, skipCause, and the
# existing lastSeenPending and reviewedOn. Two fields it does not name are set only here, in
# _HIST_PRIOR_KEY and _hist_log: the previous run's time (absent on a first run), and the rule that
# lastSeenPending holds the last review that found the item pending (the prior run's date for an
# item pending then). Labels are read from each row's own text, with tags stripped, so the
# markup can change without moving a case.
_HIST_NOW = "2026-12-03"
_HIST_PRIOR = "2026-11-26"
_HIST_PRIOR_KEY = "priorRunTime"
_HIST_PC_STEM = "_procore_review_log.json"
_HIST_NS_STEM = "_netsuite_review_log.json"
_HIST_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_HIST_ROW = re.compile(r'id="row(-?\d+)"')
_HIST_CUT = re.compile(r"</details>|<details|<summary|<h2|class=\"empty")
_HIST_SINCE_ANY = re.compile(r"\bsince (at least )?(\d{4}-\d\d-\d\d|[A-Z][a-z]{2} \d{1,2}\b"
                             r"|\d{1,2}/\d{1,2}\b|\d{1,2} [A-Z][a-z]{2}\b)")
_HIST_CONTROLS = ("<button", "<input", "<select", "<textarea")
_HIST_CAUSES = (("cost-blank", "Accepted cost is blank in Procore"),
                ("no-support", "No support attached"),
                ("support-unread", "Support could not be read"),
                ("no-folder", "Support not read: no folder connected"),
                ("not-mapped", "Cost field not mapped in setup"),
                ("proposed-mismatch", "Vendor Proposed does not match the proposal"),
                ("not-added-up", "Commitment could not be added up"),
                ("check-not-run", "A check could not run"),
                ("other", "Other"))


def _hist_text(fragment):
    """The visible text of a markup fragment: tags become spaces, entities decode, spaces collapse."""
    import html as htmllib
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def _hist_row_texts(secs):
    """{row id: visible text} for every row in the rendered sections. A row runs from its own id
    to the next row, or to the first group or heading after it, so a label is read from its own row."""
    out = {}
    for sec in secs.values():
        ms = list(_HIST_ROW.finditer(sec))
        for n, m in enumerate(ms):
            end = ms[n + 1].start() if n + 1 < len(ms) else len(sec)
            seg = sec[m.start():end]
            cut = _HIST_CUT.search(seg)
            out[m.group(1)] = _hist_text(seg[:cut.start()] if cut else seg)
    return out


def _hist_since(text, word):
    """The `<word> since ...` label in `text`, read as its parts, or None."""
    m = re.search(r"\b%s since (at least )?(.{1,40}?) · (\d+)(\+?) days" % re.escape(word), text)
    if not m:
        return None
    return {"atleast": m.group(1) is not None, "date": m.group(2), "n": m.group(3),
            "plus": m.group(4) == "+"}


def _hist_has_since(text):
    return _HIST_SINCE_ANY.search(text) is not None


def _hist_date_ok(text, iso):
    """A since date in any of the forms a page might use: ISO, 'Nov 28', '11/28' or '28 Nov'."""
    y, mo, d = (int(x) for x in iso.split("-"))
    forms = (iso, "%s %d" % (_HIST_MONTHS[mo - 1], d), "%d/%d" % (mo, d), "%d %s" % (d, _HIST_MONTHS[mo - 1]))
    return any(f in text for f in forms)


def _hist_item(plugin, rid, doc, verdict, **kw):
    """One log entry for either plugin. Procore's entry is _base's shape; NetSuite's is keyed by
    record id. A history-open NetSuite item gets the warning publish needs, so it is not demoted."""
    amount = kw.pop("amount", 1000)
    if plugin == "procore":
        b = _base(itemId=rid, docNo=doc, verdict=verdict, amount=amount)
    else:
        b = {"type": "Bill", "docNo": doc, "vendor": "V", "amount": amount, "trandate": "8/1/2026",
             "verdict": verdict, "head": "h", "facts": ["f"], "detail": "d"}
        if verdict == "history-open":
            b["poWarning"] = "Billed ahead of vendor history"
    b["reviewedOn"] = _HIST_NOW
    b.update(kw)
    return b


def _hist_log(plugin, items, prior=True, config=None):
    """The log one run writes. `prior` False is a first run: _HIST_PRIOR_KEY is then absent.
    `config`, when given, replaces the default config (Procore: a custom-tool map that leaves a subtype out)."""
    if plugin == "procore":
        log = {"lastCompletedRun": _HIST_NOW, "lastRunTime": _HIST_NOW + " 09:00", "suppressed": 0,
               "config": config or {"company": "0", "icrToolId": "0"}, "items": items}
    else:
        log = {"lastCompletedRun": _HIST_NOW, "lastRunTime": _HIST_NOW + " 09:00",
               "config": config or {"account": "1"}, "items": items}
    if prior:
        log[_HIST_PRIOR_KEY] = _HIST_PRIOR + " 09:00"
    return log


def _hist_publish(plugin, items, prior=True, config=None, prep=None, peek=None):
    root, stem = (PC, _HIST_PC_STEM) if plugin == "procore" else (NS, _HIST_NS_STEM)
    return _publish_page(root, stem, _hist_log(plugin, items, prior, config), prep=prep, peek=peek)


def _hist_blob(html):
    m = re.search(r"/\*__REVIEW_DATA__\*/(.*?)/\*__END__\*/", html, re.S)
    return json.loads(m.group(1)) if m else {}


def _hist_render(html, now=(2026, 12, 3, 9)):
    """Render a published page with its clock pinned, or return None and fail one check when the
    page's own code errors (the render is then not run again)."""
    d = tempfile.mkdtemp(dir=_run_folder())
    try:
        p = os.path.join(d, "index.html")
        with open(p, "w", encoding="utf-8") as f:
            f.write(html)
        return _render_page(p, now=now)[0]
    except SystemExit as e:
        check("history: the published page renders with no error", False, str(e)[-200:])
        return None
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _hist_controls(secs):
    return sum(sec.count(tag) for sec in secs.values() for tag in _HIST_CONTROLS)


def _hist_check_hist(name, it, exp):
    """Publish's `hist` for one row: its shape, and the k and since the contract gives it."""
    check("%s: publish keeps the row" % name, it is not None)
    if it is None:
        return
    h = it.get("hist")
    check("%s: publish writes hist with a k" % name, isinstance(h, dict) and "k" in h, h)
    if not isinstance(h, dict):
        return
    check("%s: hist keys are k, was, since, atLeast" % name,
          set(h) <= {"k", "was", "since", "atLeast"}, sorted(h))
    if exp.get("k") is not None:
        check("%s: hist.k is %s" % (name, exp["k"]), h.get("k") == exp["k"], h)
    check("%s: hist.since is %s" % (name, "set" if exp.get("since") else "empty"),
          bool(h.get("since")) == bool(exp.get("since")), h)
    if exp.get("says"):
        check("%s: hist.was names what changed" % name, bool(h.get("was")), h)
    if exp.get("atleast"):
        check("%s: hist.atLeast marks a start date that is only a floor" % name,
              bool(h.get("atLeast")), h)


def _hist_check_row(name, t, exp):
    """The labels one row shows. Scope first: the row must render before any label is read."""
    check("%s: the row renders on the page" % name, t is not None, "no row with this id")
    if t is None:
        return
    shown = lambda word: bool(re.search(r"\b%s\b" % word, t))
    check("%s: New %s" % (name, "shows" if exp.get("new") else "does not show"),
          shown("New") == bool(exp.get("new")), t[:200])
    check("%s: Changed %s" % (name, "shows" if exp.get("changed") else "does not show"),
          shown("Changed") == bool(exp.get("changed")), t[:200])
    if exp.get("says"):
        check("%s: Changed says what changed (%s)" % (name, exp["says"]),
              re.search(exp["says"], t) is not None, t[:200])
    # Unchanged is absent unless a case says otherwise: a New, Changed or since row never shows it.
    unchanged = exp.get("unchanged", False)
    if unchanged is not None:
        check("%s: Unchanged since last review %s" % (name, "shows" if unchanged else "does not show"),
              ("Unchanged since last review" in t) == bool(unchanged), t[:200])
    if exp.get("since"):
        word, iso, n = exp["since"]
        m = _hist_since(t, word)
        check("%s: reads '%s since <date> · %s days'" % (name, word, n),
              m is not None and m["n"] == n and m["plus"] == bool(exp.get("atleast"))
              and m["atleast"] == bool(exp.get("atleast")), t[:200])
        if m:
            check("%s: since label names the start date %s" % (name, iso),
                  _hist_date_ok(m["date"], iso), m["date"])
    else:
        check("%s: no since label" % name, not _hist_has_since(t), t[:200])


# The rule rows, one list per plugin: (record id, doc, verdict, history fields, expectation).
# `since` is (verdict word, start date, day count). Fixture amounts are placeholders.
_HIST_RULES = {
    "procore": (
        ("7101", "#NEW-FIRST", "flagged", {"verdictSince": _HIST_NOW},
         {"k": "new", "new": True}),
        ("7102", "#NEW-BACK", "flagged", {"lastSeenPending": "2026-11-05", "verdictSince": _HIST_NOW},
         {"k": "new", "new": True}),
        ("7103", "#CHG-VERDICT", "flagged",
         {"prevVerdict": "clear", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": _HIST_NOW, "changed": ["verdict"]},
         {"k": "chg", "changed": True, "says": r"was Clear"}),
        ("7104", "#CHG-AMOUNT", "flagged",
         {"amount": 2000, "prevVerdict": "flagged", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-28", "changed": ["amount"]},
         {"k": "chg", "changed": True, "says": r"amount was \$?1,?000", "since": ("Flagged", "2026-11-28", "5")}),
        ("7105", "#CHG-FIELD", "clear",
         {"prevVerdict": "clear", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-20", "changed": ["field:Checked figure"]},
         {"k": "chg", "changed": True, "says": r"Checked figure"}),
        ("7106", "#CHG-ATTACH", "clear",
         {"prevVerdict": "clear", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-20", "changed": ["attachment"]},
         {"k": "chg", "changed": True, "says": r"(?i)attach"}),
        ("7107", "#SINCE-HELD", "flagged",
         {"prevVerdict": "flagged", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": _HIST_PRIOR, "changed": []},
         {"k": "same", "since": ("Flagged", _HIST_PRIOR, "7")}),
        ("7108", "#UNCH-CLEAR", "clear",
         {"prevVerdict": "clear", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-20", "changed": []},
         {"k": "same", "unchanged": True}),
        ("7109", "#UNCH-TIED", "tied",
         {"prevVerdict": "tied", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-20", "changed": []},
         {"k": "same", "unchanged": True}),
        ("7110", "#PREC-NEW", "flagged",
         {"amount": 2000, "prevAmount": 1000, "lastSeenPending": "2026-11-05",
          "verdictSince": _HIST_NOW, "changed": ["amount"]},
         {"k": "new", "new": True}),
        ("7112", "#GATE-HELD", "ungated",
         {"prevVerdict": "ungated", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-22", "changed": []},
         {"k": "same", "since": ("Gate unknown", "2026-11-22", "11")}),
        ("7113", "#SKIP-HELD", "skipped",
         {"skipCause": "cost-blank", "prevVerdict": "skipped", "prevAmount": 1000,
          "lastSeenPending": _HIST_PRIOR, "verdictSince": "2026-11-30", "changed": []},
         {"k": "same", "since": ("Skipped", "2026-11-30", "3")}),
    ),
    "netsuite": (
        ("7201", "#NEW-BACK", "flagged", {"lastSeenPending": "2026-11-05", "verdictSince": _HIST_NOW},
         {"k": "new", "new": True}),
        ("7202", "#CHG-VERDICT", "flagged",
         {"prevVerdict": "clear", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": _HIST_NOW, "changed": ["verdict"]},
         {"k": "chg", "changed": True, "says": r"was Clear"}),
        ("7203", "#CHG-AMOUNT", "flagged",
         {"amount": 2000, "prevVerdict": "flagged", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-29", "changed": ["amount"]},
         {"k": "chg", "changed": True, "says": r"amount was \$?1,?000", "since": ("Flagged", "2026-11-29", "4")}),
        ("7204", "#CHG-ATTACH", "clear",
         {"prevVerdict": "clear", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-20", "changed": ["attachment"]},
         {"k": "chg", "changed": True, "says": r"(?i)attach"}),
        ("7205", "#HIST-SINCE", "history-open",
         {"prevVerdict": "history-open", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-28", "changed": []},
         {"k": "same", "since": ("History open", "2026-11-28", "5")}),
        ("7206", "#UNCH-CLEAR", "clear",
         {"prevVerdict": "clear", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": "2026-11-20", "changed": []},
         {"k": "same", "unchanged": True}),
        ("7207", "#PREC-NEW", "flagged",
         {"amount": 2000, "prevAmount": 1000, "lastSeenPending": "2026-11-05",
          "verdictSince": _HIST_NOW, "changed": ["amount"]},
         {"k": "new", "new": True}),
        ("7208", "#FLG-SINCE", "flagged",
         {"prevVerdict": "flagged", "prevAmount": 1000, "lastSeenPending": _HIST_PRIOR,
          "verdictSince": _HIST_PRIOR, "changed": []},
         {"k": "same", "since": ("Flagged", _HIST_PRIOR, "7")}),
    ),
}


def _hist_rules_items(plugin, with_history=True):
    items = {}
    for rid, doc, verdict, kw, _exp in _HIST_RULES[plugin]:
        items[rid] = _hist_item(plugin, rid, doc, verdict, **(dict(kw) if with_history else {}))
    return items


def test_history_labels():
    """Each rule, on each dashboard: New (brand new, and back after leaving the queue), Changed
    (the verdict, an amount, a checked field, an attachment), `since` on a waiting verdict held
    over two reviews, and Unchanged on a settled verdict. Precedence: New beats Changed, a held
    waiting verdict with a changed figure shows both, and `since` hides Unchanged. Tied (Procore)
    never carries `since`. Checked on publish's `hist` and on the rendered row text."""
    for plugin in ("procore", "netsuite"):
        label = "history %s" % plugin
        r, html = _hist_publish(plugin, _hist_rules_items(plugin))
        check("%s: publish runs with the history fields" % label, r.returncode == 0,
              (r.stderr or r.stdout)[-200:])
        if r.returncode != 0:
            continue
        by = {i["doc"]: i for i in _hist_blob(html).get("items", [])}
        for rid, doc, verdict, kw, exp in _HIST_RULES[plugin]:
            _hist_check_hist("%s %s" % (label, doc), by.get(doc), exp)
        secs = _hist_render(html)
        if secs is None:
            continue
        texts = _hist_row_texts(secs)
        for rid, doc, verdict, kw, exp in _HIST_RULES[plugin]:
            _hist_check_row("%s %s" % (label, doc), texts.get(rid), exp)


def test_history_first_run():
    """A first run (no prior run in the log) shows no New, Changed, since or Unchanged label on
    any row, even where the entries carry history, and the page says why."""
    for plugin in ("procore", "netsuite"):
        label = "history first run %s" % plugin
        items = {}
        for rid, doc, verdict, kw, _exp in _HIST_RULES[plugin]:
            extra = {"skipCause": kw["skipCause"]} if "skipCause" in kw else {}
            items[rid] = _hist_item(plugin, rid, doc, verdict, verdictSince=_HIST_NOW, **extra)
        r, html = _hist_publish(plugin, items, prior=False)
        check("%s: publish runs" % label, r.returncode == 0, (r.stderr or r.stdout)[-200:])
        if r.returncode != 0:
            continue
        secs = _hist_render(html)
        if secs is None:
            continue
        # Rows that sit in the list: the skipped row is in a group, checked by the page text below.
        live = [(rid, doc) for rid, doc, verdict, _kw, _e in _HIST_RULES[plugin] if verdict != "skipped"]
        texts = _hist_row_texts(secs)
        for rid, doc in live:
            _hist_check_row("%s %s" % (label, doc), texts.get(rid), {"unchanged": False})
        page = _hist_text(" ".join(secs.values()))
        check("%s: no since label anywhere on the page" % label, not _hist_has_since(page), page[:200])
        check("%s: no Unchanged label anywhere on the page" % label,
              "Unchanged since last review" not in page, page[:200])
        check("%s: the page says why there are no labels" % label,
              re.search(r"first review", page, re.I) is not None, page[:200])


def test_history_old_log_control():
    """Control, green on the old code too: a log written before history labels, with none of the new
    fields and no prior run, publishes and renders with no error and no New, Changed or Unchanged
    label. The old fields it does carry (reviewedOn, lastSeenPending) must not be read as history."""
    for plugin in ("procore", "netsuite"):
        label = "history old log %s" % plugin
        items = {
            "7401": _hist_item(plugin, "7401", "#OLD-FLG", "flagged",
                               reviewedOn=_HIST_PRIOR, lastSeenPending=_HIST_PRIOR),
            "7402": _hist_item(plugin, "7402", "#OLD-CLR", "clear",
                               reviewedOn=_HIST_PRIOR, lastSeenPending=_HIST_PRIOR),
        }
        r, html = _hist_publish(plugin, items, prior=False)
        check("%s: the old log publishes" % label, r.returncode == 0, (r.stderr or r.stdout)[-200:])
        if r.returncode != 0:
            continue
        secs = _hist_render(html)
        if secs is None:
            continue
        texts = _hist_row_texts(secs)
        check("%s: its rows render" % label, len(texts) == len(items), sorted(texts))
        for rid, it in items.items():
            t = texts.get(rid, "")
            check("%s %s: no New, Changed or Unchanged label" % (label, it["docNo"]),
                  not re.search(r"\b(New|Changed)\b", t) and "Unchanged since last review" not in t, t[:200])


def test_history_since_at_least():
    """An item logged before this shipped, held over the prior run, shows `since at least <date> ·
    N+ days` from its prior review date. Its start is a floor, so hist.atLeast is set. It is never
    New or Changed just because the history fields are missing."""
    for plugin in ("procore", "netsuite"):
        label = "history since-at-least %s" % plugin
        items = {
            "7701": _hist_item(plugin, "7701", "#OLD-FLG", "flagged",
                               reviewedOn=_HIST_PRIOR, lastSeenPending=_HIST_PRIOR),
            "7702": _hist_item(plugin, "7702", "#OLD-CLR", "clear",
                               reviewedOn=_HIST_PRIOR, lastSeenPending=_HIST_PRIOR),
        }
        r, html = _hist_publish(plugin, items)
        check("%s: publish runs" % label, r.returncode == 0, (r.stderr or r.stdout)[-200:])
        if r.returncode != 0:
            continue
        by = {i["doc"]: i for i in _hist_blob(html).get("items", [])}
        _hist_check_hist("%s #OLD-FLG" % label, by.get("#OLD-FLG"),
                         {"since": True, "atleast": True})
        secs = _hist_render(html)
        if secs is None:
            continue
        texts = _hist_row_texts(secs)
        _hist_check_row("%s #OLD-FLG" % label, texts.get("7701"),
                        {"since": ("Flagged", _HIST_PRIOR, "7"), "atleast": True})
        _hist_check_row("%s #OLD-CLR" % label, texts.get("7702"), {"unchanged": None})


def test_history_day_count_month_boundary():
    """N counts calendar days across a month end. A since date of 28 Nov reads 5 days on 3 Dec, and
    30 Nov reads 3 days, at 01:00 and at 22:00 on the same day alike. A rounding or a day-of-month
    subtraction fails here."""
    for plugin in ("procore", "netsuite"):
        label = "history day count %s" % plugin
        items = {
            "7901": _hist_item(plugin, "7901", "#BND-A", "flagged", prevVerdict="flagged",
                               prevAmount=1000, lastSeenPending=_HIST_PRIOR, verdictSince="2026-11-28",
                               changed=[]),
            "7902": _hist_item(plugin, "7902", "#BND-B", "flagged", prevVerdict="flagged",
                               prevAmount=1000, lastSeenPending=_HIST_PRIOR, verdictSince="2026-11-30",
                               changed=[]),
        }
        r, html = _hist_publish(plugin, items)
        check("%s: publish runs" % label, r.returncode == 0, (r.stderr or r.stdout)[-200:])
        if r.returncode != 0:
            continue
        for hour in (1, 22):
            secs = _hist_render(html, now=(2026, 12, 3, hour))
            if secs is None:
                continue
            texts = _hist_row_texts(secs)
            tag = "%s at %02d:00" % (label, hour)
            _hist_check_row("%s #BND-A" % tag, texts.get("7901"),
                            {"since": ("Flagged", "2026-11-28", "5"), "unchanged": False})
            _hist_check_row("%s #BND-B" % tag, texts.get("7902"),
                            {"since": ("Flagged", "2026-11-30", "3"), "unchanged": False})


def test_history_queue_sizes():
    """An empty queue renders with no row and no label. A full queue (62 held waiting items) shows
    the same since label on every row, so no row is dropped or left unlabelled."""
    for plugin in ("procore", "netsuite"):
        label = "history queue %s" % plugin
        r, html = _hist_publish(plugin, {})
        check("%s: an empty queue publishes" % label, r.returncode == 0, (r.stderr or r.stdout)[-200:])
        if r.returncode == 0:
            secs = _hist_render(html)
            if secs is not None:
                check("%s: an empty queue has no row and no label" % label,
                      _hist_row_texts(secs) == {}, sorted(_hist_row_texts(secs)))
        items = {}
        for n in range(62):
            rid = str(7800 + n)
            items[rid] = _hist_item(plugin, rid, "#FULL-%03d" % n, "flagged", prevVerdict="flagged",
                                    prevAmount=1000, lastSeenPending=_HIST_PRIOR, verdictSince="2026-11-20",
                                    changed=[])
        r, html = _hist_publish(plugin, items)
        check("%s: a full queue publishes" % label, r.returncode == 0, (r.stderr or r.stdout)[-200:])
        if r.returncode != 0:
            continue
        secs = _hist_render(html)
        if secs is None:
            continue
        texts = _hist_row_texts(secs)
        check("%s: all 62 rows render" % label, len(texts) == 62, len(texts))
        for n in range(62):
            rid = str(7800 + n)
            _hist_check_row("%s #FULL-%03d" % (label, n), texts.get(rid),
                            {"since": ("Flagged", "2026-11-20", "13"), "unchanged": False})


def test_history_published_keys():
    """Publish keeps `hist` and `cause` on a skipped row (SKIPPED_KEYS names both), and the skipped
    row's `cause` is the log's skipCause. Publish needs no clock: no day count is written."""
    mod = _load_publish(PC, "hist_keys")
    check("history keys: SKIPPED_KEYS names hist and cause",
          "hist" in mod.SKIPPED_KEYS and "cause" in mod.SKIPPED_KEYS, mod.SKIPPED_KEYS)
    r, html = _hist_publish("procore", {
        "7113": _hist_item("procore", "7113", "#SKIP-HELD", "skipped", skipCause="no-support",
                           prevVerdict="skipped", prevAmount=1000, lastSeenPending=_HIST_PRIOR,
                           verdictSince="2026-11-30", changed=[])})
    check("history keys: publish runs", r.returncode == 0, (r.stderr or r.stdout)[-200:])
    if r.returncode != 0:
        return
    it = {i["doc"]: i for i in _hist_blob(html).get("items", [])}.get("#SKIP-HELD", {})
    check("history keys: the skipped row carries hist", isinstance(it.get("hist"), dict), sorted(it))
    check("history keys: the skipped row carries its cause", it.get("cause") == "no-support",
          it.get("cause"))


def _hist_group_check(name, t, groups, expand=()):
    """Procore's skipped groups in one section's text. `groups`: (cause label, count, item docs).
    Each label appears once, carries its count, and holds its own items. `expand`: (text, label)
    pairs that must sit under that label, so a Read or Carried list stays reachable in its group."""
    found = sorted((t.find(lab), lab) for lab, _n, _d in groups if t.find(lab) >= 0)

    def under(p):
        before = [lab for q, lab in found if 0 <= q < p]
        return before[-1] if before else None

    for lab, n, docs in groups:
        check("%s: one row for %s" % (name, lab), t.count(lab) == 1, t.count(lab))
        pos = t.find(lab)
        if pos < 0:
            continue
        starts = [t.find(d) for d in docs if t.find(d) > pos]
        header = t[pos + len(lab):min(starts) if starts else len(t)]
        check("%s: %s carries its count %d" % (name, lab, n),
              re.search(r"(?<![\d,.])%d(?![\d,])" % n, header) is not None, header[:80])
        for d in docs:
            check("%s: %s sits under %s" % (name, d, lab), under(t.find(d)) == lab,
                  under(t.find(d)))
    for text, lab in expand:
        check("%s: %s stays reachable under %s" % (name, text, lab),
              under(t.find(text)) == lab, under(t.find(text)))


def test_history_skip_groups():
    """Procore's skipped items group by cause: one row per reason with its count, the items inside,
    and each item's Read and Carried forward lists still reachable inside its group. A skipped item
    with no skipCause key falls in Other and is never dropped."""
    r, html = _hist_publish("procore", {
        "7301": _hist_item("procore", "7301", "#SK-A1", "skipped", skipCause="cost-blank",
                           supportRead=["Read-one.pdf"], supportCarried=["Carried-two.pdf"]),
        "7302": _hist_item("procore", "7302", "#SK-A2", "skipped", skipCause="cost-blank"),
        "7303": _hist_item("procore", "7303", "#SK-B1", "skipped", skipCause="no-support"),
        "7304": _hist_item("procore", "7304", "#SK-C1", "skipped", skipCause="other"),
        "7305": _hist_item("procore", "7305", "#SK-N1", "skipped"),
    })
    check("skip groups: publish runs", r.returncode == 0, (r.stderr or r.stdout)[-200:])
    if r.returncode != 0:
        return
    secs = _hist_render(html)
    if secs is None:
        return
    t = _hist_text(secs.get("skipwrap", ""))
    _hist_group_check("skip groups", t, [
        ("Accepted cost is blank in Procore", 2, ["#SK-A1", "#SK-A2"]),
        ("No support attached", 1, ["#SK-B1"]),
        ("Other", 2, ["#SK-C1", "#SK-N1"]),
    ], expand=[("Read-one.pdf", "Accepted cost is blank in Procore"),
               ("Carried-two.pdf", "Accepted cost is blank in Procore")])


def test_history_skip_groups_queue_sizes():
    """Procore's skipped groups at the two sizes: an empty skipped set shows no cause group, and a
    full set (62 items across all nine causes) shows each cause once with its own count and every
    item under its cause."""
    r, html = _hist_publish("procore", {})
    check("skip groups empty: publish runs", r.returncode == 0, (r.stderr or r.stdout)[-200:])
    if r.returncode == 0:
        secs = _hist_render(html)
        if secs is not None:
            t = _hist_text(secs.get("skipwrap", ""))
            check("skip groups empty: no cause group shows",
                  not any(lab in t for _c, lab in _HIST_CAUSES), t[:200])
    # Every other "other" item has no skipCause key at all: it must still land in Other.
    items, groups = {}, {c: (lab, []) for c, lab in _HIST_CAUSES}
    keys = [c for c, _lab in _HIST_CAUSES]
    for n in range(62):
        rid, cause, doc = str(7600 + n), keys[n % len(keys)], "#FS-%03d" % n
        kw = {} if (cause == "other" and n % 2) else {"skipCause": cause}
        items[rid] = _hist_item("procore", rid, doc, "skipped", **kw)
        groups[cause][1].append(doc)
    r, html = _hist_publish("procore", items)
    check("skip groups full: publish runs", r.returncode == 0, (r.stderr or r.stdout)[-200:])
    if r.returncode != 0:
        return
    secs = _hist_render(html)
    if secs is None:
        return
    t = _hist_text(secs.get("skipwrap", ""))
    _hist_group_check("skip groups full", t, [
        (lab, len(docs), docs) for c, (lab, docs) in groups.items() if docs])


def test_history_adds_no_control():
    """No response or decision control is added (D91): the rendered controls match a page without
    the history fields. A marks key and a view key keep their names (D38, D39), and the default sort
    stays newest (D40). The labels themselves must show, so the case is red until they do."""
    for plugin in ("procore", "netsuite"):
        label = "history no-control %s" % plugin
        r1, with_html = _hist_publish(plugin, _hist_rules_items(plugin))
        r2, without_html = _hist_publish(plugin, _hist_rules_items(plugin, with_history=False))
        check("%s: both pages publish" % label, r1.returncode == 0 and r2.returncode == 0,
              (r1.stderr + r2.stderr)[-200:])
        if r1.returncode != 0 or r2.returncode != 0:
            continue
        s1 = _hist_render(with_html)
        s2 = _hist_render(without_html)
        if s1 is None or s2 is None:
            continue
        texts = _hist_row_texts(s1)
        check("%s: the labelled page shows labels" % label,
              any("since" in t or "Unchanged since last review" in t or re.search(r"\bNew\b", t)
                  for t in texts.values()), sorted(texts)[:5])
        check("%s: the same controls as a page without history" % label,
              _hist_controls(s1) == _hist_controls(s2), (_hist_controls(s1), _hist_controls(s2)))
    pc = _asset(PC, "dashboard.js")
    ns = _asset(NS, "dashboard.js")
    check("history keys: the Procore marks key and view key keep their names",
          "pc_marks_v1" in pc and 'VKEY="pc_view_v3"' in pc, "")
    check("history keys: the NetSuite marks key and view key keep their names",
          "ns_marks_v1" in ns and 'VKEY="ns_view_v2"' in ns, "")
    check("history keys: the default sort stays newest on both",
          'DEFV={sort:"newest"' in pc and 'DEFV={sort:"newest"' in ns, "")


# ------------------------------------ 31. the stamp that marks a publish (item-history-labels)
_STAMP_PLUGINS = (("procore", PC, _HIST_PC_STEM), ("netsuite", NS, _HIST_NS_STEM))


def _stamp_log(plugin, size):
    """The log a stamp case publishes: the shipped empty log, or the full-size 62-item one."""
    if size == "empty":
        return json.loads(json.dumps(_EMPTY_PROCORE if plugin == "procore" else _EMPTY_NETSUITE))
    return _big_procore_log() if plugin == "procore" else _big_netsuite_log()


def _log_bytes(d, stem):
    with open(os.path.join(d, stem), "rb") as f:
        return f.read()


def test_stamp_on_publish():
    """A successful publish sets lastPublishedRunTime to lastRunTime, on both dashboards, at an empty
    and a full-size queue. The next run reads the stamp to learn whether the baseline it finds was
    shown. Red on the pre-fix head, which wrote no stamp."""
    for plugin, root, stem in _STAMP_PLUGINS:
        for size in ("empty", "full"):
            label = "stamp %s %s" % (plugin, size)
            log = _stamp_log(plugin, size)
            seen = {}

            def peek(d, seen=seen, stem=stem):
                seen["after"] = json.loads(_log_bytes(d, stem))
            r, _html = _publish_page(root, stem, log, peek=peek)
            check("%s: publish runs" % label, r.returncode == 0, (r.stderr or r.stdout)[-200:])
            if r.returncode != 0:
                continue
            check("%s: lastPublishedRunTime is lastRunTime" % label,
                  seen["after"].get("lastPublishedRunTime") == log["lastRunTime"],
                  seen["after"].get("lastPublishedRunTime"))


def test_stamp_not_rewritten_when_equal():
    """A log whose stamp already equals lastRunTime is not written again: the bytes on disk after the
    run are the bytes it started with. Control on the pre-fix head, which never wrote a stamp. The
    mutant that writes anyway, with the equal test removed, reds it."""
    for plugin, root, stem in _STAMP_PLUGINS:
        label = "stamp equal %s" % plugin
        log = _stamp_log(plugin, "empty")
        log["lastPublishedRunTime"] = log["lastRunTime"]
        seen = {}

        def prep(d, seen=seen, stem=stem):
            seen["before"] = _log_bytes(d, stem)

        def peek(d, seen=seen, stem=stem):
            seen["after"] = _log_bytes(d, stem)
        r, html = _publish_page(root, stem, log, prep=prep, peek=peek)
        check("%s: publish runs" % label, r.returncode == 0 and html != "", (r.stderr or r.stdout)[-200:])
        if r.returncode != 0 or html == "":
            continue
        check("%s: the log bytes are unchanged" % label, seen["before"] == seen["after"],
              "%d bytes before, %d after" % (len(seen["before"]), len(seen["after"])))


def test_stamp_abort_writes_nothing():
    """A run that aborts before its page is written leaves no stamp: it stops on the unknown verdict,
    writes no page, and the log's bytes are unchanged. A stamp taken early would make the next run
    read a baseline as shown when it never was. Control on the pre-fix head. The mutant that stamps
    at the top of main reds the byte check."""
    for plugin, root, stem in _STAMP_PLUGINS:
        label = "stamp abort %s" % plugin
        log = _stamp_log(plugin, "empty")
        log["items"] = {"7999": _hist_item(plugin, "7999", "#BAD-VERDICT", "bogus")}
        seen = {}

        def prep(d, seen=seen, stem=stem):
            seen["before"] = _log_bytes(d, stem)

        def peek(d, seen=seen, stem=stem):
            seen["after"] = _log_bytes(d, stem)
        r, html = _publish_page(root, stem, log, prep=prep, peek=peek)
        check("%s: the run stops on the unknown verdict" % label,
              r.returncode != 0 and "ABORT: unknown verdict" in (r.stderr or ""),
              (r.stderr or r.stdout)[-200:])
        check("%s: no page is written" % label, html == "", "%d characters written" % len(html))
        check("%s: the log bytes are unchanged" % label, seen["before"] == seen["after"],
              "%d bytes before, %d after" % (len(seen["before"]), len(seen["after"])))


def test_stamp_write_refused():
    """A log that refuses the stamp write still publishes: exit 0, a page on disk, and a stderr note
    that the publish was not recorded. Scope first: the log must refuse the write, or the case proves
    nothing. A root account, or a filesystem that ignores the read-only flag, lets the write through."""
    for plugin, root, stem in _STAMP_PLUGINS:
        label = "stamp refused %s" % plugin
        seen = {}

        def prep(d, seen=seen, stem=stem):
            p = os.path.join(d, stem)
            os.chmod(p, stat.S_IREAD)
            try:
                with open(p, "a", encoding="utf-8"):
                    pass
                seen["refused"] = False
            except OSError:
                seen["refused"] = True
        r, html = _publish_page(root, stem, _stamp_log(plugin, "full"), prep=prep)
        check("%s: the log refuses a write" % label, seen.get("refused") is True, seen)
        if seen.get("refused") is not True:
            continue
        check("%s: publish still exits 0" % label, r.returncode == 0, (r.stderr or r.stdout)[-200:])
        check("%s: the page is written" % label, html != "", "no index.html")
        check("%s: stderr notes that the publish was not recorded" % label,
              "note: publish not recorded in the log" in (r.stderr or ""), (r.stderr or "")[-200:])


# ------------------------------- 32. the last verdict goes through the same demotion (item-history-labels)
# A custom-tool map that leaves the "Other" subtype out, so an icr row with that subtype is unmapped.
_HIST_UNMAPPED_CFG = {"company": "0", "customTools": {"Mapped": {"toolId": "9", "costFields": {}}}}
# (case, raw verdict, item fields, verdict published, (hist k, hist was) the row must read).
_DEMOTE_CASES = (
    ("unmapped subtype, clear both runs", "clear",
     {"kind": "icr", "subtype": "Other", "prevVerdict": "clear"}, "skipped", ("same", None)),
    ("cco with no wfId, flagged both runs", "flagged",
     {"kind": "cco", "prevVerdict": "flagged"}, "ungated", ("same", None)),
    ("com with no wfType, flagged both runs", "flagged",
     {"kind": "com", "prevVerdict": "flagged"}, "ungated", ("same", None)),
    ("vendor-tied on a com row, both runs", "vendor-tied",
     {"kind": "com", "wfType": "PurchaseOrderContract", "prevVerdict": "vendor-tied"},
     "skipped", ("same", None)),
    ("raw clear to raw tied, both demoted", "tied",
     {"kind": "icr", "subtype": "Other", "prevVerdict": "clear", "changed": ["verdict"]},
     "skipped", ("same", None)),
    ("control: unmapped, prev flagged, raw clear", "clear",
     {"kind": "icr", "subtype": "Other", "prevVerdict": "flagged"}, "skipped", ("chg", "was Flagged")),
)


def test_history_demoted_prev():
    """The last review's verdict goes through the same demotion as this run's, so a row demoted on
    every run never reads Changed. Each case is one row. Its published verdict is checked first, then
    its hist. The control keeps a real change visible: an unmapped row whose last review was flagged
    still reads Changed, was Flagged. Red on the pre-fix head, which compared the raw last verdict."""
    items, want = {}, {}
    for n, (name, raw, fields, pub, exp) in enumerate(_DEMOTE_CASES):
        rid, doc = str(7700 + n), "#DEM-%d" % n
        kw = dict(fields)
        kw.setdefault("lastSeenPending", _HIST_PRIOR)  # held at the prior review, so not New
        items[rid] = _hist_item("procore", rid, doc, raw, **kw)
        want[doc] = (name, pub, exp)
    r, html = _hist_publish("procore", items, config=_HIST_UNMAPPED_CFG)
    check("demoted prev: publish runs", r.returncode == 0, (r.stderr or r.stdout)[-200:])
    if r.returncode != 0:
        return
    by = {i["doc"]: i for i in _hist_blob(html).get("items", [])}
    for doc, (name, pub, exp) in want.items():
        it = by.get(doc)
        check("demoted prev %s: the row publishes as %s" % (name, pub),
              it is not None and it.get("verdict") == pub, (it or {}).get("verdict"))
        if it is None or it.get("verdict") != pub:
            continue
        h = it.get("hist") or {}
        check("demoted prev %s: hist reads %s" % (name, " ".join(x for x in exp if x)),
              (h.get("k"), h.get("was")) == exp, (h.get("k"), h.get("was")))


# NetSuite: (case, raw verdict, item fields, verdict published, (hist k, hist was) or None for a verdict-only case).
_NS_HOPEN_CASES = (
    ("history-open with no poWarning publishes as flagged", "history-open",
     {"poWarning": ""}, "flagged", None),
    ("prev history-open, no warning, reads same", "history-open",
     {"poWarning": "", "prevVerdict": "history-open"}, "flagged", ("same", None)),
    ("prev clear, no warning, stays chg was Clear", "history-open",
     {"poWarning": "", "prevVerdict": "clear"}, "flagged", ("chg", "was Clear")),
    ("prev history-open, raw clear keeps was History open", "clear",
     {"prevVerdict": "history-open"}, "clear", ("chg", "was History open")),
)


def test_history_netsuite_history_open():
    """NetSuite's history-open with no ask-AP warning publishes as flagged. Its last review is read by
    the rule: a history-open last review that this run demoted reads same, a clear one reads Changed,
    was Clear, and a different last verdict stays as the log has it, was History open. Red on the
    pre-fix head, where a demoted last review read Changed, was History open."""
    items, want = {}, {}
    for n, (name, raw, fields, pub, exp) in enumerate(_NS_HOPEN_CASES):
        rid, doc = str(7750 + n), "#NSH-%d" % n
        kw = dict(fields)
        kw.setdefault("lastSeenPending", _HIST_PRIOR)  # held at the prior review, so not New
        items[rid] = _hist_item("netsuite", rid, doc, raw, **kw)
        want[doc] = (name, pub, exp)
    r, html = _hist_publish("netsuite", items)
    check("history-open: publish runs", r.returncode == 0, (r.stderr or r.stdout)[-200:])
    if r.returncode != 0:
        return
    by = {i["doc"]: i for i in _hist_blob(html).get("items", [])}
    for doc, (name, pub, exp) in want.items():
        it = by.get(doc)
        check("history-open %s: the row publishes as %s" % (name, pub),
              it is not None and it.get("verdict") == pub, (it or {}).get("verdict"))
        if it is None or it.get("verdict") != pub or exp is None:
            continue
        h = it.get("hist") or {}
        check("history-open %s: hist reads %s" % (name, " ".join(x for x in exp if x)),
              (h.get("k"), h.get("was")) == exp, (h.get("k"), h.get("was")))


# ------------------------------------------ 33-34. the wording of two dashboard lines (item-history-labels)
def test_first_review_line():
    """The footer's first-run line says exactly "First review: labels start with the next run." on
    both dashboards. Scope first: the footer must render and say Reviewed."""
    line = "First review: labels start with the next run."
    for plugin in ("procore", "netsuite"):
        for state, items in (("rows", _hist_rules_items(plugin)), ("empty queue", {})):
            label = "first review line %s %s" % (plugin, state)
            r, html = _hist_publish(plugin, items, prior=False)
            check("%s: publish runs" % label, r.returncode == 0, (r.stderr or r.stdout)[-200:])
            if r.returncode != 0:
                continue
            secs = _hist_render(html)
            if secs is None:
                continue
            foot = _hist_text(secs.get("freshtext", ""))
            check("%s: the footer renders" % label, "Reviewed" in foot, foot[:200])
            if "Reviewed" not in foot:
                continue
            check("%s: the footer says the first-run line exactly" % label, line in foot, foot[:200])


def test_skip_lead_line():
    """Procore's skipped section leads with a line that ends "Grouped by cause." and no longer tells the
    reader to open a cause. Scope first: the section must hold its heading."""
    r, html = _hist_publish("procore", {"7650": _hist_item("procore", "7650", "#LEAD-SK", "skipped",
                                                           skipCause="cost-blank")})
    check("skip lead: publish runs", r.returncode == 0, (r.stderr or r.stdout)[-200:])
    if r.returncode != 0:
        return
    secs = _hist_render(html)
    if secs is None:
        return
    sk = secs.get("skipwrap", "")
    check("skip lead: the section has its heading", "Not ready for review" in _hist_text(sk),
          _hist_text(sk)[:120])
    m = re.search(r'<p class="seclead">(.*?)</p>', sk, re.S)
    lead = _hist_text(m.group(1)) if m else ""
    check("skip lead: the lead ends 'Grouped by cause.' with no 'open a cause' clause",
          lead.endswith("Grouped by cause.") and "open a cause" not in lead, lead[-120:])


def main():
    print("Skill code checks\n")
    if shutil.which("node"):
        test_extractor()
        test_page_budget()
        test_gate_states()
        test_sniff()
        test_sheets()
        test_po_line()
        test_carried_attachments()
        test_verdict_render_guard()
        test_deadline_helper()
    else:
        print("  SKIP  node not on PATH - extractor, page budget, gate states, "
              "sniff, sheets, poLine, carried attachments, verdict render "
              "guard and the __deadline helper not run")
    test_fetch_timeouts()
    test_step3_previous_requisition()
    test_midrun_stop_rule()
    test_retry_timeout_pairing()
    test_step4_dispatch_under_deadline()
    if shutil.which("node"):
        test_procore_dispatch_timeout_classes()
        test_netsuite_open_timeout()
        test_procore_read_failed_body()
        test_netsuite_stale_doc_and_caller()
    test_cco_demotion()
    test_commitment_kind()
    test_custom_tool_subtype()
    test_tied_verdict()
    if shutil.which("node"):
        test_vendor_tied_verdict()
        test_vendor_tied_icr_only()
    test_vendor_tied_vocabulary_checks()
    test_history_open_vocabulary_checks()
    test_history_open_needs_warning()
    if shutil.which("node"):
        test_history_open_verdict()
        test_history_open_warning_not_clipped()
    test_field_run()
    test_cut_always_fields()
    test_cut_conditional_fields()
    if shutil.which("node"):
        test_cut_render_same()
    if shutil.which("node"):
        test_stripped_js_parses()
    test_render_fits_one_read()
    test_each_shipped_script_has_one_section()
    test_lone_script_publishes()
    test_lone_script_ignores_stale_siblings()
    test_generated_section_is_current()
    test_validate_asset_note_skips_build_inputs()
    test_build_keeps_strings_and_refuses_unsafe_sources()
    test_unclosed_script_or_style_refuses()
    test_shipped_script_fits_one_read()
    test_step0_copies_one_file()
    test_generated_section_holds_no_shared_marker()
    test_netsuite_published_page_is_stripped()
    test_netsuite_blank_id_no_link()
    test_step0_write_states()
    test_login_states()
    test_netsuite_multifile_carry()
    test_dashboard_view()
    test_po_identity_rules()
    test_read_docx()
    if shutil.which("node"):
        test_guard_fires_in_widget_host()
        test_guard_banners()
        test_guard_early_error_and_late_code()
        test_dead_fallback_gone()
        test_detail_cap()
    test_published_page_has_no_comments()
    test_temp_run_folder_sweep()
    test_shell_needs_dashboard_js()
    test_default_publish_inlines_shell()
    test_default_publish_creates_no_script()
    test_pinned_shell_publishes_cdn_tags()
    test_history_published_keys()
    test_stamp_on_publish()
    test_stamp_not_rewritten_when_equal()
    test_stamp_abort_writes_nothing()
    test_stamp_write_refused()
    test_history_demoted_prev()
    test_history_netsuite_history_open()
    if shutil.which("node"):
        test_first_review_line()
        test_skip_lead_line()
        test_history_labels()
        test_history_first_run()
        test_history_old_log_control()
        test_history_since_at_least()
        test_history_day_count_month_boundary()
        test_history_queue_sizes()
        test_history_skip_groups()
        test_history_skip_groups_queue_sizes()
        test_history_adds_no_control()
    if shutil.which("node"):
        test_cdn_page_inline_scripts_run()
        test_cdn_script_created_by_code()
        test_cdn_script_error_shows_cdn_banner()
        test_cdn_script_unreported_shows_cdn_banner()
        test_guard_waits_for_loader()
    else:
        print("  SKIP  node not on PATH - the CDN script cases (35-37) not run")
    print()
    if failures:
        print("FAILED: " + "; ".join(failures))
        sys.exit(1)
    print("OK: all skill code checks passed")


if __name__ == "__main__":
    main()
