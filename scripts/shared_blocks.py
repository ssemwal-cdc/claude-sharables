#!/usr/bin/env python3
"""Canonical source for the blocks both plugins carry verbatim.

The two plugins cannot share code at run time: ${CLAUDE_PLUGIN_ROOT} resolves per
plugin, and a git-subdir install ships only plugins/<name>/, so every shipped file has
to be complete on its own. What they can share is a *maintainer-side* canonical copy
plus a check that the shipped copies still match it.

That matters because the drift is not hypothetical. As of 2026-08-24 the two dashboard
templates were 54.5% line-identical and the two publish scripts 54.9%, kept in step by
hand, and 10 of the 22 commits that ever touched a SKILL.md had to touch both. Six
defects had accumulated in the gap - a fail-open verdict, a never-pruned mark store, a
money card with no rollover - each one a case where one copy learned something and the
other never did. This turns that class of drift into a failed build.

  plugins/_shared/<name>.block   canonical content, exactly as it appears in both files
  <any plugin file>              the same content, fenced by markers naming the block

Markers are matched by name, not by comment syntax, so each site uses whatever comment
is valid there - // in a script block, # in Python, <!-- --> in markup:

    //__SHARED:dash-nav__
    ...content...
    //__END_SHARED:dash-nav__

plugins/_shared/ is invisible to validate.py (it skips names starting with "_") and is
not part of any plugin, so it never ships. Usage:

    python3 scripts/shared_blocks.py --check    # what validate.py runs
    python3 scripts/shared_blocks.py --sync     # push canonical into every marked site, then build the pages
    python3 scripts/shared_blocks.py --pin <full sha>   # write the sha and sha384 into each template's CDN tags
"""
import base64, hashlib, os, posixpath, re, subprocess, sys, urllib.parse

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARED = os.path.join(REPO, "plugins", "_shared")
PLUGINS = os.path.join(REPO, "plugins")
SCAN_EXT = (".html", ".py", ".md", ".css", ".js")

BEGIN = re.compile(r"^(?P<indent>[ \t]*)(?P<pre>.*?)__SHARED:(?P<name>[a-z0-9][a-z0-9-]*)__")
END = re.compile(r"__END_SHARED:(?P<name>[a-z0-9][a-z0-9-]*)__")


def canonical_path(name):
    return os.path.join(SHARED, name + ".block")


def plugin_files():
    """Every candidate file inside a real (non-underscore) plugin."""
    for entry in sorted(os.listdir(PLUGINS)):
        if entry.startswith("_"):
            continue
        root = os.path.join(PLUGINS, entry)
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for fn in sorted(filenames):
                if fn.endswith(SCAN_EXT):
                    yield os.path.join(dirpath, fn)


def find_blocks(text, path):
    """Yield (name, start_line, end_line) for each marked region; body is the lines between."""
    lines = text.split("\n")
    open_at = {}
    out = []
    for i, line in enumerate(lines):
        e = END.search(line)
        if e:
            name = e.group("name")
            if name not in open_at:
                raise SystemExit("ABORT: %s line %d closes block %r that was never opened"
                                 % (path, i + 1, name))
            out.append((name, open_at.pop(name), i))
            continue
        b = BEGIN.match(line)
        if b:
            name = b.group("name")
            if name in open_at:
                raise SystemExit("ABORT: %s line %d reopens block %r" % (path, i + 1, name))
            open_at[name] = i
    if open_at:
        raise SystemExit("ABORT: %s never closes block(s): %s"
                         % (path, ", ".join(sorted(open_at))))
    return lines, out


def run(sync=False):
    problems, synced, seen = [], [], {}
    for path in plugin_files():
        rel = os.path.relpath(path, REPO)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        if "__SHARED:" not in text:
            continue
        lines, blocks = find_blocks(text, rel)
        changed = False
        for name, a, b in sorted(blocks, key=lambda t: -t[1]):
            cp = canonical_path(name)
            if not os.path.isfile(cp):
                problems.append("%s: block %r has no canonical file at %s"
                                % (rel, name, os.path.relpath(cp, REPO)))
                continue
            with open(cp, encoding="utf-8") as fh:
                want = fh.read()
            want_lines = want.split("\n")
            if want_lines and want_lines[-1] == "":
                want_lines.pop()
            have_lines = lines[a + 1:b]
            seen.setdefault(name, []).append(rel)
            if have_lines == want_lines:
                continue
            if sync:
                lines[a + 1:b] = want_lines
                changed = True
                synced.append("%s: %s" % (rel, name))
            else:
                problems.append(
                    "%s: block %r has drifted from %s\n      %s"
                    % (rel, name, os.path.relpath(cp, REPO),
                       _first_diff(have_lines, want_lines)))
        if sync and changed:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines))
    return problems, synced, seen


def _first_diff(have, want):
    for i in range(max(len(have), len(want))):
        h = have[i] if i < len(have) else "<missing>"
        w = want[i] if i < len(want) else "<missing>"
        if h != w:
            return "first difference at block line %d:\n        shipped:   %s\n        canonical: %s" % (
                i + 1, h.strip()[:96], w.strip()[:96])
    return "lengths differ"


CDN_PIN = re.compile(r"cdnjs\.cloudflare\.com/ajax/libs/([A-Za-z0-9._-]+)/([0-9][0-9A-Za-z.-]*)")


def check_pins():
    """Both skills load the same libraries from cdnjs; the pinned versions must agree.

    This is deliberately not a shared block. The loaders sit inside ```javascript fences that
    scripts/test_skill_code.py extracts and evaluates, and the two skills wrap them in different
    prose because NetSuite loads pdf.js in the record tab (the media.nl fetch needs the session
    cookie) while Procore loads it in an S3 scratch tab. The surrounding text differs for real
    reasons; only the version may not. A one-sided bump is the drift that matters here - the
    xlsx pin is 0.18.5 specifically, a version whose known CVEs were accepted on the reasoning
    that parsing happens in a session-less tab, and that reasoning is per-plugin.

    That session-less-tab reasoning holds for Procore only. NetSuite loads its libraries in the
    record tab, because the media.nl fetch needs the session cookie, so a workbook parsed on the
    NetSuite side is parsed inside an authenticated tab. D86, SheetJS pin target, names 0.20.2 as
    the first version fixing both accepted CVEs, and keeps the 0.18.5 pin because cdnjs mirrors
    npm and npm stopped at 0.18.5. This function still only checks that the two plugins agree.
    """
    pins = {}
    for path in plugin_files():
        rel = os.path.relpath(path, REPO)
        with open(path, encoding="utf-8") as fh:
            for lib, ver in CDN_PIN.findall(fh.read()):
                pins.setdefault(lib, {}).setdefault(ver, set()).add(rel)
    problems = []
    for lib, vers in sorted(pins.items()):
        if len(vers) > 1:
            detail = "; ".join("%s in %s" % (v, ", ".join(sorted(f)))
                               for v, f in sorted(vers.items()))
            problems.append("cdnjs %s is pinned to more than one version - %s. Bump it in both "
                            "plugins or neither." % (lib, detail))
    return problems, {lib: next(iter(v)) for lib, v in pins.items() if len(v) == 1}


SKILL_TPL_VER = re.compile(r"(?:ships layout template|does not say) `(v\d+)`")
TPL_MARKER = re.compile(r"layout template (v\d+)")
SCRIPT_TPL_VER = re.compile(r'^TEMPLATE_VERSION = "(v\d+)"', re.M)


def check_template_versions():
    """The template version has three sites per plugin and all of them must agree.

    SKILL.md states the expected version; the template carries it as a marker; the publish
    script pins it as a constant. The script/template pair only catches a *torn* sync - both
    files are copied together, so a uniformly stale workspace has them agreeing and publishes
    silently (verified 2026-08-24). SKILL.md is the fixed point that catches that, because it
    always ships with the plugin. Which only works if the number it states is right, hence this.
    """
    problems = []
    for entry in sorted(os.listdir(PLUGINS)):
        if entry.startswith("_"):
            continue
        root = os.path.join(PLUGINS, entry)
        skills = os.path.join(root, "skills")
        if not os.path.isdir(skills):
            continue
        for skill in sorted(os.listdir(skills)):
            sd = os.path.join(skills, skill)
            found = {}
            for label, rel, rx in (
                ("SKILL.md", "SKILL.md", SKILL_TPL_VER),
                ("template", os.path.join("assets", "dashboard_template.html"), TPL_MARKER),
                ("script", os.path.join("assets", "publish_dashboard.py"), SCRIPT_TPL_VER),
            ):
                fp = os.path.join(sd, rel)
                if not os.path.isfile(fp):
                    continue
                with open(fp, encoding="utf-8") as fh:
                    hits = rx.findall(fh.read())
                if not hits:
                    continue
                # EVERY site in the file must agree, not just the first. Procore once stated
                # v5 in its Step 0 header and tested for v4 two lines below, so the check that
                # exists to detect a stale workspace would have called a current one stale and
                # passed a stale one - and a search() that stopped at the first match saw only
                # the correct half.
                if len(set(hits)) > 1:
                    problems.append(
                        "%s/%s: %s states more than one template version (%s) - they must agree"
                        % (entry, skill, label, ", ".join(sorted(set(hits)))))
                found[label] = hits[0]
            if len(found) < 3:
                if "template" in found or "script" in found:
                    missing = {"SKILL.md", "template", "script"} - set(found)
                    problems.append(
                        "%s/%s: template version stated in %d of 3 sites - missing %s. "
                        "SKILL.md must say \"ships layout template `vN`\" so a stale "
                        "workspace can be detected." % (entry, skill, len(found),
                                                        ", ".join(sorted(missing))))
                continue
            if len(set(found.values())) > 1:
                problems.append(
                    "%s/%s: template version disagrees across its three sites - %s. "
                    "Bump all three together." % (entry, skill,
                        ", ".join("%s=%s" % kv for kv in sorted(found.items()))))
    return problems


VERDICT_ALLOWLIST = re.compile(r'^VERDICTS = \((.*?)\)', re.M | re.S)
# Matches ==, ===, != and !== alike. The inequality form matters: Procore carried
# `verdict !== "gone"` for a while, which is a filter that can never exclude anything, and a
# regex that only looked for equality reported the file clean.
VERDICT_TEST = re.compile(r'verdict\s*[!=]==?\s*"([a-z-]+)"')


def check_verdict_vocabulary():
    """A template may only test verdicts its own publish script can emit.

    Found 2026-08-24 by reading docs against code: Procore's template filtered an "actioned
    bin" on `verdict === "gone"`, which Step 6 never defines and the publish script's VERDICTS
    allowlist would abort on - so the bin had never rendered in any run, and the skill's
    carry-forward rule was retaining items for a UI that could not exist. NetSuite's
    equivalent was dead for a different reason (a never-assigned live-queue variable).

    Both were invisible to every gate: nothing checked that the page's branches were reachable.
    This is that check. It is deliberately narrow - one string compared against one allowlist,
    in the same skill folder - because that is the part a machine can settle.
    """
    problems = []
    for entry in sorted(os.listdir(PLUGINS)):
        if entry.startswith("_"):
            continue
        skills = os.path.join(PLUGINS, entry, "skills")
        if not os.path.isdir(skills):
            continue
        for skill in sorted(os.listdir(skills)):
            assets = os.path.join(skills, skill, "assets")
            script = os.path.join(assets, "publish_dashboard.py")
            tpl = os.path.join(assets, "dashboard_template.html")
            if not os.path.isfile(tpl):
                continue
            js = os.path.join(assets, "dashboard.js")
            with open(tpl, encoding="utf-8") as fh:
                is_shell = "data-dash=" in fh.read()
            if is_shell and not os.path.isfile(js):
                # A shell (it names its asset tags with data-dash) holds no page code. A skipped
                # read would pass a page whose every branch is unchecked, so a missing
                # dashboard.js is a failure.
                problems.append(
                    "%s/%s: dashboard.js is missing beside dashboard_template.html. The shell "
                    "carries no page code, so its verdict branches cannot be checked. Restore "
                    "dashboard.js." % (entry, skill))
            if not os.path.isfile(script):
                continue
            with open(script, encoding="utf-8") as fh:
                m = VERDICT_ALLOWLIST.search(fh.read())
            if not m:
                continue
            allowed = set(re.findall(r'"([a-z-]+)"', m.group(1)))
            # The page's branches live in dashboard.js since the split. The shell is still read,
            # because a verdict test written into it would run just the same.
            tested = set()
            for part in (tpl, js):
                if os.path.isfile(part):
                    with open(part, encoding="utf-8") as fh:
                        tested |= set(VERDICT_TEST.findall(fh.read()))
            for bad in sorted(tested - allowed):
                problems.append(
                    "%s/%s: the dashboard page (template or dashboard.js) branches on verdict %r, which "
                    "publish_dashboard.py's VERDICTS allowlist (%s) can never emit - that "
                    "branch is unreachable. Either add the verdict to the allowlist and to "
                    "SKILL.md's Step 6 vocabulary, or delete the branch."
                    % (entry, skill, bad, ", ".join(sorted(allowed))))
    return problems


# retired: see branch archive/actionable-retired, actionable-retired/scripts/shared_blocks.cut.py, review-only-mode
def check_capability_verdicts():
    """A capability table may only name verdicts its own publish script can emit.

    NetSuite's table said a missing attachment makes the item `skipped` -- a verdict its
    VERDICTS tuple does not contain and publish_dashboard.py aborts on. The row was almost
    certainly copied from Procore, where `skipped` is real. Nothing caught it, because
    check_verdict_vocabulary() reads the *template's* branches, not the SKILL.md prose that
    tells a run which verdict to assign. This closes that side.
    """
    problems = []
    for entry in sorted(os.listdir(PLUGINS)):
        if entry.startswith("_"):
            continue
        skills = os.path.join(PLUGINS, entry, "skills")
        if not os.path.isdir(skills):
            continue
        for skill in sorted(os.listdir(skills)):
            sd = os.path.join(skills, skill)
            script = os.path.join(sd, "assets", "publish_dashboard.py")
            md = os.path.join(sd, "SKILL.md")
            if not (os.path.isfile(script) and os.path.isfile(md)):
                continue
            m = VERDICT_ALLOWLIST.search(open(script, encoding="utf-8").read())
            if not m:
                continue
            allowed = set(re.findall(r'"([a-z-]+)"', m.group(1)))
            text = open(md, encoding="utf-8").read()
            # Only the capability table's absence-behaviour column, which is where a run is
            # told what to do when a capability is missing.
            for row in re.findall(r"^\|\s*`(?:core|connector|attachment|record|queue)`\s*\|"
                                  r"[^|]*\|([^|]*)\|\s*$", text, re.M):
                for verdict in re.findall(r"`([a-z-]+)`", row):
                    if verdict in ("core", "connector", "attachment", "record", "queue"):
                        continue
                    if verdict in ("clear", "history-open", "flagged", "skipped", "ungated", "tied", "vendor-tied") and verdict not in allowed:
                        problems.append(
                            "%s/%s: the capability table tells a run to mark an item `%s`, "
                            "which is not in that plugin's VERDICTS (%s) - publish_dashboard.py "
                            "aborts on it."
                            % (entry, skill, verdict, ", ".join(sorted(allowed))))
    return problems


# retired: see branch archive/actionable-retired, actionable-retired/scripts/shared_blocks.cut.py, review-only-mode
def check_onboarding_page():
    """docs/onboarding.html is served verbatim by GitHub Pages, so its structure is load-bearing.

    CLAUDE.md asserted four tests over this file and no file in the repo read that path, so all
    four were claims rather than checks. These are the properties that are genuinely checkable
    without a browser: it decodes as UTF-8 (it was authored as an artifact fragment and every dash
    and arrow becomes mojibake without the charset), it is a complete document, and every
    var(--token) it uses is defined on BARE :root - that last one is what stops the page rendering
    one theme's text on the other theme's ground for a reader on the default "system" setting.
    Anything genuinely visual still has to be eyeballed by a person; do not add assertions about
    chip rows or paragraph placement here, which is what the deleted claims tried to do.
    """
    rel = os.path.join("docs", "onboarding.html")
    fp = os.path.join(REPO, rel)
    if not os.path.isfile(fp):
        return ["%s is missing. D94, onboarding lives in the skill: GitHub Pages serves this "
                "exact path, so its absence is a build failure, not a skip." % rel]
    problems = []
    raw = open(fp, "rb").read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return ["%s does not decode as UTF-8 (%s) - Pages serves it verbatim, so every dash and "
                "arrow in it would render as mojibake" % (rel, exc)]
    if not text.lstrip()[:15].lower().startswith("<!doctype"):
        problems.append("%s has no doctype - Pages serves the file verbatim, so it must be a "
                        "complete HTML document, not an artifact fragment" % rel)
    if "charset" not in text[:600]:
        problems.append("%s declares no <meta charset> in its head" % rel)
    if not text.rstrip().endswith("</html>"):
        problems.append("%s does not close </html>" % rel)
    used = set(re.findall(r"var\(--([\w-]+)\)", text))
    m = re.search(r":root\s*\{(.*?)\}", text, re.S)
    defined = set(re.findall(r"--([\w-]+)\s*:", m.group(1))) if m else set()
    for tok in sorted(used - defined):
        problems.append("%s uses var(--%s) but does not define it on bare :root - a token defined "
                        "only inside a media query renders the wrong theme for anyone on the "
                        "default 'system' setting" % (rel, tok))
    return problems


# Every check each skill runs, as declared by its Step 4/5 check registry. Hardcoded on
# purpose: the registry is prose, and prose can lose a row in an edit without anything
# noticing. That is the failure this guards - not a wrong id, but a check that quietly
# stops being declared. Adding or removing a check therefore takes two edits, which is
# the intended friction rather than an oversight.
#
# The capability column is NOT hardcoded. It is validated against the capability table
# the same SKILL.md declares immediately above its registry, so the two cannot drift
# apart and a new capability needs no change here.
REGISTRY_MANIFEST = {
    "netsuite-approval-double-check": {
        "ns.header-tie", "ns.line-tie", "ns.internal-consistency", "ns.proration",
        "ns.support-adequacy", "ns.po-linkage", "ns.typed-reference",
        "ns.billed-to-date", "ns.zero-evidence",
        # supply-chain lens
        "ns.receipt-match", "ns.po-price-variance", "ns.lead-time",
    },
    "procore-open-items-review": {
        "pc.icr-cost-impact", "pc.icr-proposal-tie", "pc.icr-phase-sum",
        "pc.icr-proposed-delta", "pc.icr-placeholder", "pc.icr-impact-support-tie",
        "pc.icr-vendor-proposed-tie",
        "pc.inv-g702",
        "pc.inv-support-tie", "pc.inv-sequence", "pc.inv-duplicates",
        "pc.inv-retainage", "pc.inv-waiver-span",
        "pc.cco-line-sum", "pc.cco-pci-tie", "pc.cco-icr-tie",
        "pc.com-line-sum", "pc.com-support-tie", "pc.com-line-integrity",
        "pc.com-retainage", "pc.com-queue-context",
        # delivery lens
        "pc.del-schedule-impact", "pc.del-scope-affected", "pc.del-ofci",
        # design lens
        "pc.dsn-change-origin", "pc.dsn-drawing-ref", "pc.dsn-unknown-workflow",
    },
}

# `core` always runs and is never selectable. Every other lens runs only when
# config.focus.lenses names it. A new lens is a deliberate change, not a typo, so it
# lands here at the same time as the rows that use it.
REGISTRY_LENSES = {"core", "supply-chain", "delivery", "design"}

_ROW = re.compile(r"^\|(.+)\|\s*$", re.M)


def _table_rows(block, ncols):
    """Body rows of the markdown tables in `block` that have exactly ncols cells.

    Walks in order so the row immediately before each `|---|` rule can be dropped as that
    table's header - a header whose first cell happens to look like an id would otherwise
    be validated as one. Cells are unwrapped from backticks, since the tables render ids
    and capabilities as code spans.
    """
    rows = []
    for m in _ROW.finditer(block):
        cells = [c.strip().strip("`") for c in m.group(1).split("|")]
        if set("".join(cells)) <= set("-: "):
            if rows:
                rows.pop()          # the line above a rule is the header
            continue
        rows.append(cells)
    return [r for r in rows if len(r) == ncols]


def check_check_registry():
    """Each SKILL.md's check registry must declare every check, with a known lens and a
    capability its own capability table defines.

    The registry exists so a later lens can select on checks by id. It is descriptive in
    this phase - `core` is the whole table, so absent config runs exactly what these
    skills have always run. This check is what stops it silently ceasing to be complete.
    """
    problems = []
    for entry in sorted(os.listdir(PLUGINS)):
        if entry.startswith("_"):
            continue
        skills = os.path.join(PLUGINS, entry, "skills")
        if not os.path.isdir(skills):
            continue
        for skill in sorted(os.listdir(skills)):
            expected = REGISTRY_MANIFEST.get(skill)
            if expected is None:
                continue
            fp = os.path.join(skills, skill, "SKILL.md")
            if not os.path.isfile(fp):
                continue
            text = open(fp, encoding="utf-8").read()
            m = re.search(r"^### Check registry$(.*?)^### ", text, re.M | re.S)
            if not m:
                problems.append(
                    "%s/%s: SKILL.md has no '### Check registry' section. Every check must "
                    "declare an id, a lens and a capability, or a lens can never select on "
                    "it." % (entry, skill))
                continue
            block = m.group(1)
            caps = {c[0] for c in _table_rows(block, 3)}
            rows = _table_rows(block, 4)
            found = {r[0] for r in rows}
            for bad in sorted(expected - found):
                problems.append(
                    "%s/%s: check %s is in REGISTRY_MANIFEST but no longer declared in the "
                    "Check registry table. A check that stops being declared cannot be "
                    "selected, gated, or reported as not run - re-add the row, or drop it "
                    "from the manifest in the same commit." % (entry, skill, bad))
            for bad in sorted(found - expected):
                problems.append(
                    "%s/%s: Check registry declares %s, which is not in REGISTRY_MANIFEST "
                    "in scripts/shared_blocks.py. Add it there in the same commit."
                    % (entry, skill, bad))
            for cells in rows:
                cid, lens, cap = cells[0], cells[1], cells[2]
                if lens not in REGISTRY_LENSES:
                    problems.append(
                        "%s/%s: check %s declares lens %r, which is not in REGISTRY_LENSES "
                        "(%s)." % (entry, skill, cid, lens,
                                   ", ".join(sorted(REGISTRY_LENSES))))
                if cap not in caps:
                    problems.append(
                        "%s/%s: check %s needs capability %s, which its own capability table "
                        "does not define (%s). A capability with no stated absence behaviour "
                        "is a check that can fail silently."
                        % (entry, skill, cid, cap, ", ".join(sorted(caps)) or "none"))
    return problems


# A pinned asset is fetched from jsdelivr at a commit of this repo. Code at a sha never changes, so
# the check proves the sha is real, merged, still equal to HEAD's file, and hashed right. It also
# refuses any other load in a template shell (D95, a skill never shapes its way past a filter): a
# load the check does not recognise would be the hole.
PLACEHOLDER = "__PIN_SHA__"  # the split lane's contract: publish inlines while a tag holds __PIN_
SRI_PLACEHOLDER = {"link": "__PIN_CSS_SRI__", "script": "__PIN_JS_SRI__"}
PIN_URL = re.compile(r"https://cdn\.jsdelivr\.net/gh/ssemwal-cdc/claude-sharables@(?P<sha>[^/]+)/(?P<path>.+)")
CDN_URL = re.compile(r"""(?:https?:)?//(?:cdn\.jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com|esm\.sh)(?![\w-])"""
                     r"""(?:[/:?#][^\s"'`)<>\\]*)?""", re.I)
CSS_IMPORT = re.compile(r"""@import(?![\w-])\s*(?:url\(\s*)?["']?([^"')\s;]+)""", re.I)
# One tag pattern for every tag, so a quoted attribute value (which may hold "<!--" or ">") is never
# read as markup. A comment only counts where a tag could start.
_ATTRS = r"""(?:[^>"']|"[^"]*"|'[^']*')*"""
TAG = re.compile(r"<!--.*?-->|<(?P<n>[A-Za-z][\w:-]*)(?P<a>%s)>" % _ATTRS, re.S)
ATTR = re.compile(r"""([\w:-]+)\s*(?:=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?""")


def _scan(text):
    """Yield ("tag", name, attrs span, attrs dict) for each <script> and <link>, and
    ("body", name, text, span) for each inline <script> or <style> body. Comments are skipped."""
    pos = 0
    while True:
        m = TAG.search(text, pos)
        if not m:
            return
        pos, name = m.end(), (m.group("n") or "").lower()
        if name not in ("script", "style", "link"):
            continue
        attrs = {}
        for a, q, r, u in ATTR.findall(m.group("a")):
            attrs.setdefault(a.lower(), next((v for v in (q, r, u) if v), ""))
        if name != "style":
            yield "tag", name, m.span("a"), attrs
        if name != "link":
            end = re.compile(r"</%s\s*>" % name, re.I).search(text, pos)
            start, stop = pos, (end.start() if end else len(text))
            body = text[start:stop]
            pos = end.end() if end else len(text)
            if body.strip():
                yield "body", name, body, (start, stop)


def _git(root, *args):
    """(exit code, stdout bytes). Exit code None when git cannot run."""
    try:
        p = subprocess.run(["git", "-C", root, *args], capture_output=True)
    except OSError:
        return None, b""
    return p.returncode, p.stdout


def _sri(data):
    return "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode("ascii")


def _asset_files(root):
    plugins = os.path.join(root, "plugins")
    for plugin in sorted(os.listdir(plugins)) if os.path.isdir(plugins) else []:
        for dirpath, _dirs, files in os.walk(os.path.join(plugins, plugin, "skills")):
            if os.path.basename(dirpath) == "assets":
                for fn in sorted(files):
                    if fn.endswith((".html", ".css", ".js")):
                        yield os.path.join(dirpath, fn)


def _check_url(root, where, url, tag=None, attrs=None, own=""):
    """[(state, message)] for one load URL in a shell. tag is "script" or "link" for a tag, whose
    integrity and crossorigin are checked too. own is this shell's assets directory, repo-relative:
    a pin may name only a file there. Three states, never a boolean: a clone that cannot
    answer is unknown. Outside CI that is a note; in CI it is a problem (see collect_problems)."""
    pm, out = PIN_URL.match(url), []
    if not pm:
        return [("fail", "%s: %r is not the pinned form https://cdn.jsdelivr.net/gh/ssemwal-cdc/"
                         "claude-sharables@<40 hex>/<path>. Nothing else may load." % (where, url))]
    sha, path = pm.group("sha"), urllib.parse.unquote(pm.group("path"))
    if tag and (attrs or {}).get("crossorigin") != "anonymous":
        out.append(("fail", '%s: crossorigin="anonymous" is missing, so the browser skips the sha384 check' % where))
    if own and not posixpath.normpath(path).startswith(own + "/"):
        out.append(("fail", "%s: %s is not in this shell's own assets (%s/)" % (where, path, own)))
    if sha == PLACEHOLDER:
        # no sha to read it at yet, so the file must be in the working tree
        if own and not os.path.isfile(os.path.join(root, *path.split("/"))):
            out.append(("fail", "%s: %s is not a file in this shell's own assets (%s/)" % (where, path, own)))
        if tag and attrs.get("integrity") != SRI_PLACEHOLDER[tag]:
            out.append(("fail", "%s: placeholder pin with integrity other than %s" % (where, SRI_PLACEHOLDER[tag])))
        return out or [("ok", "%s: unpinned; publish inlines" % where)]
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        return out + [("fail", "%s: pin %r is not 40 hex characters. A short sha or a ref can move." % (where, sha))]
    shallow = _git(root, "rev-parse", "--is-shallow-repository")[1].strip() == b"true"
    have = _git(root, "cat-file", "-e", sha + "^{commit}")[0]
    # a copy with no .git cannot read any commit, so a missing pin there is unknown, not absent
    # .git is a dir in a clone and a file in a worktree; either one means a repo is there
    no_repo = have not in (None, 0) and not os.path.exists(os.path.join(root, ".git"))
    if have is None or (have != 0 and (shallow or no_repo)):
        return out + [("unknown", "%s: unknown whether pin %s is valid; this clone is shallow or has no git" % (where, sha[:12]))]
    if have != 0:
        return out + [("fail", "%s: pin %s does not exist in this repo" % (where, sha))]
    anc = _git(root, "merge-base", "--is-ancestor", sha, "HEAD")[0]
    if anc == 1 and not shallow:
        out.append(("fail", "%s: pin %s is not an ancestor of HEAD, so a fork or unmerged commit could serve it" % (where, sha)))
    elif anc != 0:
        out.append(("unknown", "%s: unknown whether pin %s is an ancestor of HEAD" % (where, sha[:12])))
    rc, pinned = _git(root, "cat-file", "blob", "%s:%s" % (sha, path))
    if rc != 0:
        return out + [("fail", "%s: %s does not exist at pin %s" % (where, path, sha))]
    if _git(root, "cat-file", "blob", "HEAD:" + path) != (0, pinned):
        out.append(("fail", "%s: %s at HEAD and at pin %s differ. Re-run `shared_blocks.py --pin`." % (where, path, sha)))
    if tag and _sri(pinned) not in attrs.get("integrity", "").split():
        out.append(("fail", "%s: integrity is not the sha384 of the stored blob at the pin (want %s)" % (where, _sri(pinned))))
    return out or [("ok", "%s: pin %s verified" % (where, sha[:12]))]


def _tag_url(name, attrs):
    return attrs.get("src" if name == "script" else "href")


# A shell loads dashboard.js by code, because a script tag written in the page never runs in the
# chat widget (F217) and one added by code does. The loader body makes the element, sets src,
# integrity and crossOrigin as properties, and attaches it. No tag exists to read, so this body
# is the only place the integrity check can happen: it is held to the same rules as a tag.
_CREATE = re.compile(r"""createElement\s*\(""")
_SETATTR = re.compile(r"""setAttribute\s*\(""")
_ASSIGN = r"""\.%s\s*=(?!=)"""
_LITERAL = r"""\.%s\s*=\s*(["'])(?P<v>[^"'\n]*)\1"""
LOADER_SRC, LOADER_SRC_ANY = re.compile(_LITERAL % "src"), re.compile(_ASSIGN % "src")
LOADER_SRI, LOADER_CO = re.compile(_LITERAL % "integrity"), re.compile(_LITERAL % "crossOrigin")


def _blank_js_comments(body):
    """body with each // and /* */ comment turned to spaces (newlines kept), so every offset
    still points at the same place. A comment opener inside a '', "" or `` string is text. A regex
    literal is not parsed: one that holds a quote can hide a later comment, which stays visible."""
    out, i, n, quote = [], 0, len(body), ""
    while i < n:
        c = body[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(body[i + 1])
                i += 1
            elif c == quote:
                quote = ""
        elif c in "\"'`":
            quote = c
            out.append(c)
        elif body.startswith("//", i) or body.startswith("/*", i):
            line = body.startswith("//", i)
            end = body.find("\n" if line else "*/", i + 2)
            end = n if end < 0 else (end if line else end + 2)
            out.append("".join(ch if ch == "\n" else " " for ch in body[i:end]))
            i = end - 1
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _call_args(body, opener):
    """The first argument text of each call that opener (a regex ending at the open paren) finds in
    body, comments already blanked."""
    args = []
    for m in opener.finditer(body):
        i, depth, quote = m.end(), 0, ""
        while i < len(body):
            c = body[i]
            if quote:
                if c == "\\":
                    i += 1
                elif c == quote:
                    quote = ""
            elif c in "\"'`":
                quote = c
            elif c in "([{":
                depth += 1
            elif depth == 0 and c in ",)]}":
                break
            elif c in ")]}":
                depth -= 1
            i += 1
        args.append(body[m.end():i].strip())
    return args


def _loader_parts(body):
    """None when this inline script body creates no script element. Otherwise (srcs, sris, anon,
    loose): each src and integrity string literal as (value, span in body), the count of crossOrigin
    = "anonymous" assignments, and loose, true when a src is assigned from something other than a
    string literal, or an element is made by a createElement form that could name a script but is
    not the literal "script" (a template string, a variable, an expression, another case), or
    src, integrity or crossorigin is set with setAttribute. A loose body cannot be checked, so it
    is refused. Comments are ignored."""
    body = _blank_js_comments(body)
    loader = bad = False
    for arg in _call_args(body, _CREATE):
        lit = re.fullmatch(r"""(["'])(?P<v>[^"'`\\]*)\1""", arg)
        if lit and lit.group("v") == "script":
            loader = True
        elif not lit or lit.group("v").lower() == "script":
            loader = bad = True
    if not loader:
        return None
    for arg in _call_args(body, _SETATTR):  # a second way to set what the check reads
        lit = re.fullmatch(r"""(["'])(?P<v>[^"'`\\]*)\1""", arg)
        bad = bad or not lit or lit.group("v").lower() in ("src", "integrity", "crossorigin")
    srcs = [(m.group("v"), m.span("v")) for m in LOADER_SRC.finditer(body)]
    sris = [(m.group("v"), m.span("v")) for m in LOADER_SRI.finditer(body)]
    anon = sum(m.group("v") == "anonymous" for m in LOADER_CO.finditer(body))
    return srcs, sris, anon, bad or len(LOADER_SRC_ANY.findall(body)) != len(srcs)


def _check_loader(root, where, parts, own):
    """[(state, message)] for a loader body's src literals. Each is checked as a pinned tag is: its
    integrity must be the sha384 of the blob at the pin, and every src needs crossOrigin
    "anonymous". Several srcs in one body share the body's integrity values."""
    srcs, sris, anon, loose = parts
    if loose or not srcs:
        return [("fail", "%s: a script created by code must be made with createElement(\"script\") and set "
                         "src to a pinned URL written as a string, so the check can read it" % where)]
    attrs = {"integrity": " ".join(v for v, _ in sris), "crossorigin": "anonymous" if anon >= len(srcs) else ""}
    out = []
    for url, _span in srcs:
        out += _check_url(root, where, url, "script", attrs, own)
    return out


def check_asset_pins(root=REPO):
    """[(state, message)] over plugins/*/skills/*/assets. In an .html shell every script src, link href,
    CSS @import and CDN URL string must be the pinned form or the placeholder form. In a .css or .js
    asset no CDN URL may appear: the fixed code never loads more code."""
    results = []
    for path in _asset_files(root):
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        own = posixpath.dirname(rel)
        if not path.endswith(".html"):
            results += [("fail", "%s: loads %s from a CDN; an asset must not load more code" % (rel, u.group(0)))
                        for u in CDN_URL.finditer(text)]
            if path.endswith(".css"):
                results += [("fail", "%s: @import of %r is refused; an asset must not load more code" % (rel, u))
                            for u in CSS_IMPORT.findall(text)]
            continue
        for kind, name, *rest in _scan(text):
            if kind == "tag":
                url = _tag_url(name, rest[1])
                if url is not None and not url.startswith("data:"):
                    results += _check_url(root, "%s <%s>" % (rel, name), url, name, rest[1], own)
                continue
            if name == "style":  # an @import loads CSS with no integrity check, so it is refused even when pinned
                results += [("fail", "%s inline <style>: @import of %r is refused; load CSS with a pinned <link>"
                                     % (rel, u)) for u in CSS_IMPORT.findall(rest[0]) if not u.startswith("data:")]
            handled = set()
            parts = _loader_parts(rest[0]) if name == "script" else None
            if parts:
                results += _check_loader(root, "%s inline <script>" % rel, parts, own)
                handled = {u for u, _ in parts[0]}
            for u in (m.group(0) for m in CDN_URL.finditer(rest[0])):
                if u not in handled:
                    results += _check_url(root, "%s inline <%s>" % (rel, name), u, own=own)
    return results


def _set_attr(attrs, name, value):
    """Set one attribute in an attrs string, quoted, unquoted or bare, without adding a second."""
    pat = re.compile(r"""(\s)%s(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'>]+))?(?=[\s/]|$)""" % name, re.I)
    if pat.search(attrs):
        return pat.sub(lambda m: '%s%s="%s"' % (m.group(1), name, value), attrs, 1)
    return attrs.rstrip() + ' %s="%s"' % (name, value)


def pin_templates(sha, root=REPO):
    """Write sha, the sha384 of each asset blob at sha, and crossorigin into every pinned or
    placeholder tag. Touches no version line. Exits non-zero on zero tags or any tag it skips,
    and writes nothing then. Returns the pinned count."""
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        sys.exit("--pin needs a full 40 hex sha, got %r" % sha)
    plan, skipped = [], []
    for path in _asset_files(root):
        if not path.endswith(".html"):
            continue
        with open(path, encoding="utf-8", newline="") as fh:
            text = fh.read()
        edits = []
        for kind, name, *rest in _scan(text):
            parts = _loader_parts(rest[0]) if kind == "body" and name == "script" else None
            if parts:
                # A loader body: write the commit into its one src URL and the blob's sha384 into
                # its one integrity string. crossOrigin is the code's own line; the check reads it.
                where, (srcs, sris, _anon, loose) = os.path.relpath(path, root), parts
                if loose or len(srcs) != 1 or len(sris) != 1:
                    skipped.append("%s loader: needs one src string and one integrity string" % where)
                    continue
                pm = PIN_URL.match(srcs[0][0])
                rc, blob = _git(root, "cat-file", "blob", "%s:%s" % (sha, urllib.parse.unquote(pm.group("path")))) if pm else (1, b"")
                if not pm or rc != 0:
                    skipped.append("%s loader: %r is not a pinned URL at %s" % (where, srcs[0][0], sha))
                    continue
                at = rest[1][0]
                new_url = srcs[0][0].replace("@" + pm.group("sha") + "/", "@" + sha + "/", 1)
                edits += sorted([((at + srcs[0][1][0], at + srcs[0][1][1]), new_url),
                                 ((at + sris[0][1][0], at + sris[0][1][1]), _sri(blob))])
                continue
            url = _tag_url(name, rest[1]) if kind == "tag" else None
            if not url or url.startswith("data:"):
                continue
            pm = PIN_URL.match(url)
            if not pm:
                skipped.append("%s <%s> %r" % (os.path.relpath(path, root), name, url))
                continue
            rc, blob = _git(root, "cat-file", "blob", "%s:%s" % (sha, urllib.parse.unquote(pm.group("path"))))
            if rc != 0:
                skipped.append("%s <%s>: %s is not at %s" % (os.path.relpath(path, root), name, pm.group("path"), sha))
                continue
            new = _set_attr(text[slice(*rest[0])], "src" if name == "script" else "href",
                            url.replace("@" + pm.group("sha") + "/", "@" + sha + "/", 1))
            new = _set_attr(_set_attr(new, "integrity", _sri(blob)), "crossorigin", "anonymous")
            edits.append((rest[0], new))
        plan.append((path, text, edits))
    if skipped or not any(e for _p, _t, e in plan):
        sys.exit("--pin wrote nothing. " + ("Skipped: " + "; ".join(skipped) if skipped else "No pinned or placeholder tag found."))
    count = 0
    for path, text, edits in plan:
        for (a, b), new in reversed(edits):
            text = text[:a] + new + text[b:]
        if edits:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
            count += len(edits)
            print("pinned %s" % os.path.relpath(path, root).replace(os.sep, "/"))
    return count


def _build_page_module():
    """scripts/build_page.py, loaded by its path beside this file, so a copy of the repo checks
    its own build."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "build_page", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_page.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def asset_dirs():
    """Every plugins/*/skills/*/assets folder that holds a publish script."""
    for entry in sorted(os.listdir(PLUGINS)):
        skills = os.path.join(PLUGINS, entry, "skills")
        if entry.startswith("_") or not os.path.isdir(skills):
            continue
        for skill in sorted(os.listdir(skills)):
            d = os.path.join(skills, skill, "assets")
            if os.path.isfile(os.path.join(d, "publish_dashboard.py")):
                yield d


def built_pages(sync=False):
    """(problems, synced) for the page section each publish script carries between
    `#__BUILT:page__` and `#__END_BUILT:page__`. The section is the page built from the folder's
    template, stylesheet and script (scripts/build_page.py). With sync, a stale section is
    rewritten; without, it is a problem that names the section and the script."""
    problems, synced, bp = [], [], None
    for d in asset_dirs():
        bp = bp or _build_page_module()
        script = os.path.relpath(os.path.join(d, "publish_dashboard.py"), REPO).replace(os.sep, "/")
        try:
            path, old, new = bp.built_script(d)
        except bp.Refusal as e:
            problems.append("%s: BUILT:page cannot be built. %s" % (script, e))
            continue
        if new == old:
            continue
        if sync:
            bp.write(d)
            synced.append("%s: BUILT:page" % script)
        else:
            problems.append("%s: the generated section BUILT:page is stale. It no longer matches "
                            "dashboard_template.html, dashboard.css and dashboard.js beside it. "
                            "Run `python3 scripts/shared_blocks.py --sync`." % script)
    return problems, synced


def _in_ci():
    """True when GITHUB_ACTIONS or CI is set to "true"."""
    return any(os.environ.get(k, "").lower() == "true" for k in ("GITHUB_ACTIONS", "CI"))


def collect_problems(sync=False):
    """The one list of shared-block checks. --check and validate.py both call it, so a check added
    here runs in CI. Returns (problems, synced, seen, cdnjs pins, notes)."""
    problems, synced, seen = run(sync=sync)
    # After the block sync, because the stylesheet and script carry shared blocks of their own.
    built_problems, built_synced = built_pages(sync=sync)
    problems += built_problems
    synced += built_synced
    problems += ["plugins/_shared/%s is not referenced by any plugin file" % n for n in orphan_canonicals(seen)]
    pin_problems, pins = check_pins()
    problems += pin_problems
    problems += check_template_versions()
    problems += check_verdict_vocabulary()
    problems += check_check_registry()
    problems += check_capability_verdicts()
    # retired: see branch archive/actionable-retired, actionable-retired/scripts/shared_blocks.cut.py, review-only-mode
    problems += check_onboarding_page()
    results = check_asset_pins()
    problems += [m for st, m in results if st == "fail"]
    # unknown is never a pass. Outside CI it is a note: a local shallow clone or a copy with no .git
    # cannot answer. In CI every job checks out full history, so an unknown read there means the
    # check could not read its input, and that is a problem (ci-unknown-is-red).
    if _in_ci():
        problems += ["%s (in CI this is a problem: the check could not read its input)" % m
                     for st, m in results if st == "unknown"]
        notes = [m for st, m in results if "unpinned" in m and st != "unknown"]
    else:
        notes = [m for st, m in results if st == "unknown" or "unpinned" in m]
    return problems, synced, seen, pins, notes

# retired: see branch archive/actionable-retired, actionable-retired/scripts/shared_blocks.cut.py, review-only-mode
def orphan_canonicals(seen):
    if not os.path.isdir(SHARED):
        return []
    return [f for f in sorted(os.listdir(SHARED))
            if f.endswith(".block") and f[:-len(".block")] not in seen]


def main():
    if "--pin" in sys.argv:
        i = sys.argv.index("--pin")
        print("pinned %d tag(s)" % pin_templates(sys.argv[i + 1] if i + 1 < len(sys.argv) else ""))
        # The --cdn page holds the pinned tags, so a pin makes its section stale.
        built_problems, built_synced = built_pages(sync=True)
        for s in built_synced:
            print("synced " + s)
        if built_problems:
            sys.exit("; ".join(built_problems))
        return
    sync = "--sync" in sys.argv
    if not sync and "--check" not in sys.argv:
        sys.exit(__doc__)
    problems, synced, seen, pins, notes = collect_problems(sync=sync)
    for n in notes:
        print("note: " + n)
    if sync:
        for s in synced:
            print("synced " + s)
        print("%d block(s) written" % len(synced) if synced
              else "nothing to sync - every shipped copy already matches canonical")
    if problems:
        print("\nFAIL: shared blocks out of step\n", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        print("\nFix the canonical file in plugins/_shared/ and run "
              "`python3 scripts/shared_blocks.py --sync`, so the fix reaches both "
              "plugins instead of one.", file=sys.stderr)
        sys.exit(1)
    total = sum(len(v) for v in seen.values())
    print("OK: %d shared block(s) across %d site(s), all matching canonical"
          % (len(seen), total))
    if pins:
        print("    cdnjs pins agree: " + ", ".join("%s %s" % kv for kv in sorted(pins.items())))


if __name__ == "__main__":
    main()
