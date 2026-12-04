#!/usr/bin/env python3
"""Build the page into a publish script, so the script is the whole run.

    python3 scripts/build_page.py <assets dir>

<assets dir> holds dashboard_template.html, dashboard.css, dashboard.js and publish_dashboard.py.
The build rewrites the section between `#__BUILT:page__` and `#__END_BUILT:page__` in that
script. The section holds two pages as raw strings:

  PAGE_DEFAULT  the shell with its stylesheet and script inlined, so the page carries no loader
                code. The chat widget never runs a <script src> written in the page, so this is
                the page a normal run publishes.
  PAGE_CDN      the shell with its pinned stylesheet link and its script loader kept and no code
                inlined. The loader is an inline <script id="dash-loader"> that creates the
                dashboard script by code, which the widget does run. A link or loader that still
                holds a __PIN_ token has no CDN copy to point at, so it is inlined.

Comments are stripped from every page. Strings, template literals, regex literals and text
nodes are kept byte for byte; the scan reads them as the language does, so a comment opener inside
one is no comment. The `/*__REVIEW_DATA__*/` and `/*__END__*/` sentinels stay.

The build refuses, by file and cause, a source it cannot embed as a raw string: a `'''`, a
trailing backslash, a SHARED: marker in the built page, a <script> or <style> that never closes.
A refusal exits non-zero and leaves the script as it was.

`shared_blocks.py --sync` runs this after the block sync, and `--check` reports a stale section.
"""
import os, re, sys

BEGIN = "#__BUILT:page__"
END = "#__END_BUILT:page__"
SCRIPT = "publish_dashboard.py"
TEMPLATE, CSS, JS = "dashboard_template.html", "dashboard.css", "dashboard.js"

# Where a `/` that follows one of these starts a regex literal and not a division.
_REGEX_AFTER = set("(,=:[!&|?{};+-*%<>~^")
_REGEX_WORDS = {"return", "typeof", "case", "do", "else", "in", "of", "void", "delete", "throw",
                "new", "instanceof", "yield", "await"}
# An asset in the shell: the stylesheet's data-dash <link> tag, or the script's loader, an inline
# <script id="dash-loader"> that creates the dashboard script by code.
ASSET_TAG = re.compile(r'<link\b[^>]*\bdata-dash="css"[^>]*>'
                       r'|<script\b[^>]*\bid="dash-loader"[^>]*>.*?</script>', re.S)
_OPEN = re.compile(r"""<!--|<(?P<n>script|style)\b(?:[^>"']|"[^"]*"|'[^']*')*>""", re.I)


class Refusal(Exception):
    """A source the build will not embed. The message names the file and the cause."""


class _Scan:
    """One pass over JavaScript or CSS that drops comments and copies everything else.

    A `/* */` comment goes wherever it sits outside a string, template literal or regex
    literal. A `//` comment goes only when it is the first thing on its line: an end-of-line
    `//` is left whole, because the scan cannot tell it from a URL's `//` in every source.
    A line a comment leaves empty goes with it.
    """

    def __init__(self, src, lang, keep):
        self.s, self.lang, self.keep = src, lang, keep
        self.out, self.ls = [], 0     # output characters; index where the current line starts
        self.last, self.word = "", ""  # last significant character, and the word it ends

    def put(self, text):
        for ch in text:
            self.out.append(ch)
            if ch == "\n":
                self.ls = len(self.out)

    def code(self, ch):
        self.put(ch)
        if ch.isalnum() or ch in "_$":
            self.word = self.word + ch if self.last.isalnum() or self.last in "_$" else ch
            self.last = ch
        elif not ch.isspace():
            self.last, self.word = ch, ""

    def value(self):
        self.last, self.word = '"', ""

    def blank_line(self):
        return not "".join(self.out[self.ls:]).strip(" \t")

    def drop(self, j):
        """A comment ends at j. Drop it, and its line too when nothing else is on that line."""
        k = self.s.find("\n", j)
        rest = self.s[j:k if k >= 0 else len(self.s)]
        if self.blank_line() and not rest.strip(" \t"):
            del self.out[self.ls:]
            return k + 1 if k >= 0 else len(self.s)
        return j

    def string(self, i):
        s, q, j = self.s, self.s[i], i + 1
        while j < len(s):
            if s[j] == "\\":
                j += 2
            elif s[j] == q:
                j += 1
                break
            elif s[j] == "\n":   # an unterminated string ends at its line, so one quote in text
                break            # (a lone apostrophe) cannot swallow the rest of the file
            else:
                j += 1
        self.put(s[i:j])
        self.value()
        return j

    def template(self, i):
        s, j = self.s, i + 1
        self.put("`")
        while j < len(s):
            ch = s[j]
            if ch == "\\":
                self.put(s[j:j + 2])
                j += 2
            elif ch == "`":
                self.put("`")
                self.value()
                return j + 1
            elif ch == "$" and s[j + 1:j + 2] == "{":
                self.put("${")
                j = self.js(j + 2, True)
                self.put("}")
                j += 1
            else:
                self.put(ch)
                j += 1
        raise Refusal("a template literal never closes")

    def regex(self, i):
        """Copy a regex literal, or return None when the line holds no closing slash."""
        s, j, in_class = self.s, i + 1, False
        while j < len(s) and s[j] != "\n":
            if s[j] == "\\":
                j += 1
            elif s[j] == "[":
                in_class = True
            elif s[j] == "]":
                in_class = False
            elif s[j] == "/" and not in_class:
                j += 1
                while j < len(s) and s[j].isalpha():
                    j += 1
                self.put(s[i:j])
                self.value()
                return j
            j += 1
        return None

    def block(self, i):
        j = self.s.find("*/", i + 2)
        if j < 0:
            raise Refusal("a /* comment never closes")
        text = self.s[i:j + 2]
        if text in self.keep:
            self.put(text)
            return j + 2
        return self.drop(j + 2)

    def js(self, i, nested=False):
        s, n, depth = self.s, len(self.s), 0
        while i < n:
            c = s[i]
            if c in "\"'":
                i = self.string(i)
            elif c == "`":
                i = self.template(i)
            elif c == "/" and s[i + 1:i + 2] == "*":
                i = self.block(i)
            elif c == "/" and s[i + 1:i + 2] == "/":
                k = s.find("\n", i)
                k = n if k < 0 else k
                if self.blank_line():
                    del self.out[self.ls:]
                    i = min(k + 1, n)
                else:
                    self.put(s[i:k])
                    i = k
            elif c == "/" and (self.last == "" or self.last in _REGEX_AFTER
                               or (self.last.isalnum() or self.last in "_$")
                               and self.word in _REGEX_WORDS):
                j = self.regex(i)
                if j is None:
                    self.code(c)
                    i += 1
                else:
                    i = j
            elif nested and c == "{":
                depth += 1
                self.code(c)
                i += 1
            elif nested and c == "}":
                if depth == 0:
                    return i
                depth -= 1
                self.code(c)
                i += 1
            else:
                self.code(c)
                i += 1
        if nested:
            raise Refusal("a ${ in a template literal never closes")
        return i

    def css(self):
        s, n, i = self.s, len(self.s), 0
        while i < n:
            c = s[i]
            if c in "\"'":
                i = self.string(i)
            elif c == "/" and s[i + 1:i + 2] == "*":
                i = self.block(i)
            elif s[i:i + 4].lower() == "url(" and s[i + 4:].lstrip()[:1] not in ("", '"', "'"):
                j = s.find(")", i)
                j = n if j < 0 else j + 1     # an unquoted url() holds text no comment opens
                self.put(s[i:j])
                i = j
            else:
                self.put(c)
                i += 1
        return "".join(self.out)


def strip_js(src, keep=()):
    sc = _Scan(src, "js", keep)
    sc.js(0)
    return "".join(sc.out)


def strip_css(src, keep=()):
    return _Scan(src, "css", keep).css()


def strip_html(src, keep=()):
    """Drop HTML comments and strip the script and style bodies by their own language. Markup text
    is copied whole, so an apostrophe in it starts no string."""
    out, i = [], 0
    while True:
        m = _OPEN.search(src, i)
        if not m:
            out.append(src[i:])
            return "".join(out)
        out.append(src[i:m.start()])
        if m.group(0) == "<!--":
            j = src.find("-->", m.end())
            if j < 0:
                raise Refusal("an HTML comment never closes")
            i = j + 3
            while i < len(src) and src[i] in " \t":
                i += 1
            if src[i:i + 1] == "\n":
                i += 1
            continue
        out.append(m.group(0))
        end = re.compile(r"</%s\s*>" % m.group("n"), re.I).search(src, m.end())
        if not end:
            raise Refusal("a <%s> never closes" % m.group("n").lower())
        j = end.start()
        body = src[m.end():j]
        out.append((strip_js if m.group("n").lower() == "script" else strip_css)(body, keep))
        i = j


def fill_assets(tpl, css, js, inline_all):
    """Replace each unpinned (or, with inline_all, every) asset tag or loader by the asset's own
    bytes."""
    def one(m):
        kind = "css" if m.group(0).startswith("<link") else "js"
        if "__PIN_" not in m.group(0) and not inline_all:
            return m.group(0)
        body = css if kind == "css" else js
        tag = "style" if kind == "css" else "script"
        return "<%s>\n%s</%s>" % (tag, body if body.endswith("\n") else body + "\n", tag)
    return ASSET_TAG.sub(one, tpl)


def _read(d, name):
    with open(os.path.join(d, name), encoding="utf-8") as fh:   # text mode: CRLF reads as LF
        text = fh.read()
    if "'''" in text:
        raise Refusal("%s holds ''', which a raw ''' string cannot carry. Rewrite that text." % name)
    if text.rstrip().endswith("\\"):
        raise Refusal("%s ends in a trailing backslash, which would escape the closing quotes of "
                      "the embedded string. Remove it." % name)
    return text


def build_pages(d):
    """(default page, cdn page) built from the three sources in folder d."""
    keep = _sentinels(d)
    tpl, css, js = (_read(d, n) for n in (TEMPLATE, CSS, JS))
    try:
        shell = strip_html(tpl, keep)
    except Refusal as e:
        raise Refusal("%s: %s" % (TEMPLATE, e))
    try:
        css = strip_css(css)
    except Refusal as e:
        raise Refusal("%s: %s" % (CSS, e))
    try:
        js = strip_js(js)
    except Refusal as e:
        raise Refusal("%s: %s" % (JS, e))
    pages = (fill_assets(shell, css, js, True), fill_assets(shell, css, js, False))
    for label, page in zip(("default page", "cdn page"), pages):
        if "'''" in page:
            raise Refusal("the %s holds ''' once its comments are stripped. Rewrite the text "
                          "that joins into it." % label)
        if page.rstrip().endswith("\\"):
            raise Refusal("the %s ends in a trailing backslash" % label)
        if "SHARED:" in page:
            raise Refusal("the %s holds SHARED: text. A shared-block marker belongs in a comment, "
                          "and comments are stripped." % label)
        if page.count(keep[0]) != 1 or page.count(keep[1]) != 1:
            raise Refusal("%s: needs exactly one %s and one %s" % (TEMPLATE, keep[0], keep[1]))
    return pages


def _sentinels(d):
    """The data-block sentinels, read from the script that uses them, so they have one home."""
    with open(os.path.join(d, SCRIPT), encoding="utf-8") as fh:
        m = re.search(r'^S, E = "(/\*[^"]*\*/)", "(/\*[^"]*\*/)"', fh.read(), re.M)
    if not m:
        raise Refusal('%s: no `S, E = "/*...*/", "/*...*/"` line to read the sentinels from' % SCRIPT)
    return m.group(1), m.group(2)


def section(default, cdn):
    return "\n".join((
        BEGIN,
        "# Generated by scripts/build_page.py from dashboard_template.html, dashboard.css and "
        "dashboard.js.",
        "# Edit those three files, then run `python3 scripts/shared_blocks.py --sync`. Never edit "
        "this section.",
        "PAGE_DEFAULT = r'''" + default + "'''",
        "PAGE_CDN = r'''" + cdn + "'''",
        END))


def built_script(d):
    """(script path, its current text, its text with a fresh section). Raises Refusal."""
    path = os.path.join(d, SCRIPT)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(END) < text.index(BEGIN):
        raise Refusal("%s needs exactly one %s and one %s, in that order." % (SCRIPT, BEGIN, END))
    b, e = text.index(BEGIN), text.index(END) + len(END)
    return path, text, text[:b] + section(*build_pages(d)) + text[e:]


def write(d):
    """Rewrite the section in folder d's script. Returns True when the script changed."""
    path, old, new = built_script(d)
    if new == old:
        return False
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(new)
    return True


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    d = sys.argv[1]
    try:
        changed = write(d)
    except Refusal as e:
        sys.exit("REFUSED: %s: %s\nNo section was written." % (os.path.join(d, SCRIPT), e))
    except OSError as e:
        sys.exit("REFUSED: %s\nNo section was written." % e)
    print("%s: %s" % (os.path.join(d, SCRIPT), "section rebuilt" if changed else "section already current"))


if __name__ == "__main__":
    main()
