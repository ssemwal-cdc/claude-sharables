#!/usr/bin/env python3
"""Enforce the bump D43 cannot enforce: a skill that changes must raise its version.

D43 (docs/decisions/skill-version-lines.md) makes validate.py assert the four version
sites agree with each other. It says outright: "It cannot enforce the bump." PR #19
(2026-09-16) proved the gap real - both skills gained a new Absolute rule and Step 9,
and the version line on each stayed exactly where it was.

This compares the current tree against a base ref (the branch's merge-base with
main, or the ref VALIDATE_BASE_REF names). For every skill whose files changed
since that base, the version number on HEAD must be higher than the version on the
base. A skill whose SKILL.md git sees as renamed (its skill or plugin folder moved)
is compared against its old path on the base, so a move does not escape the rule. A
skill absent from the base, and not the target of a rename, is new: it must carry
version 1 (D43, "A new skill starts at version 1.").

A skill whose dashboard.css, dashboard.js or dashboard_template.html changed must also
change TEMPLATE_VERSION in its assets/publish_dashboard.py (D88, the version bump is a
check, not a habit). Otherwise a stale workspace copy passes the template check.

Run standalone:

    python3 scripts/check_version_bump.py [base-ref]

validate.py imports run() and folds any problems into the build gate.
"""
import os
import posixpath
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shared_blocks import SCRIPT_TPL_VER  # noqa: E402 - the one reader of TEMPLATE_VERSION

REPO =os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION_RE = re.compile(r"^\*\*Skill version (\d+) — \d{4}-\d{2}-\d{2}\.\*\*", re.M)
SKILL_PATH_RE = re.compile(r"^plugins/([^/]+)/skills/([^/]+)/")
DASHBOARD_ASSETS = ("dashboard.css", "dashboard.js", "dashboard_template.html")


def _git(*args):
    # encoding is pinned to UTF-8: the default locale encoding on Windows is not
    # UTF-8, and `git show` on a file with an em dash then decodes to a
    # replacement character, which VERSION_RE never matches.
    return subprocess.run(
        ["git", *args], cwd=REPO, capture_output=True, text=True,
        encoding="utf-8", check=False
    )


def _resolve_base(explicit):
    candidates = [explicit] if explicit else []
    candidates += [os.environ.get("VALIDATE_BASE_REF"), "origin/main", "main"]
    for ref in candidates:
        if ref and _git("rev-parse", "--verify", "--quiet", ref).returncode == 0:
            return ref
    return None


def _version_at(ref, path):
    """Return the skill version number SKILL.md carries at ref, or None."""
    if ref is None:
        full = os.path.join(REPO, path)
        if not os.path.isfile(full):
            return None
        with open(full, encoding="utf-8") as fh:
            text = fh.read()
    else:
        shown = _git("show", f"{ref}:{path}")
        if shown.returncode != 0:
            return None  # path did not exist at ref - a new skill
        text = shown.stdout
    m = VERSION_RE.search(text)
    return int(m.group(1)) if m else None


def run(base_ref=None):
    """Return (problems, note). One or the other is always empty."""
    base = _resolve_base(base_ref)
    if base is None:
        return [], "no base ref to diff against (no origin/main, no main) - bump check skipped"

    merge_base = _git("merge-base", base, "HEAD")
    if merge_base.returncode != 0:
        return [], f"no merge-base with {base} - bump check skipped"
    range_spec = f"{merge_base.stdout.strip()}..HEAD"

    diff = _git("diff", "--name-status", "--find-renames", range_spec)
    if diff.returncode != 0:
        return [], f"'git diff {range_spec}' failed - bump check skipped"
    changed = [line.split("\t") for line in diff.stdout.splitlines()]
    if not changed:
        return [], "no commits ahead of %s - bump check skipped" % base

    touched_skills = {}
    renamed_from = {}  # new path -> its path at the merge base
    for status, *paths in changed:
        path = paths[-1]
        if status.startswith("R"):
            renamed_from[path] = paths[0]
        m = SKILL_PATH_RE.match(path)
        if m:
            touched_skills.setdefault((m.group(1), m.group(2)), []).append(path)

    problems = []
    for (plugin, skill), paths in sorted(touched_skills.items()):
        skill_md = f"plugins/{plugin}/skills/{skill}/SKILL.md"
        new = _version_at(None, skill_md)
        if new is None:
            continue  # validate.py's own frontmatter check already fails this
        base_md = renamed_from.get(skill_md, skill_md)
        old = _version_at(merge_base.stdout.strip(), base_md)
        if old is None:
            if new != 1:  # new skill - D43, "A new skill starts at version 1."
                problems.append(
                    f"{plugin}/{skill} is new but carries skill version {new} - a new "
                    f"skill starts at version 1. If this is a rename git could not detect "
                    f"(SKILL.md rewritten over 50%), land the rename in its own PR first. "
                    f"See D43, four synced version sites."
                )
            continue
        if new <= old:
            name = f"{plugin}/{skill}"
            if base_md != skill_md:
                m = SKILL_PATH_RE.match(base_md)  # None when moved in from outside plugins/
                name = f"{'/'.join(m.groups()) if m else base_md} -> {name}"
            problems.append(
                f"{name} changed ({len(paths)} file(s), e.g. {paths[0]}) but "
                f"the skill version stayed at {old} - bump it past {old} in this commit. "
                f"See D43, four synced version sites."
            )
        problems += _template_problems(plugin, skill, base_md, changed,
                                       merge_base.stdout.strip())
    return problems, ""


def _template_version_at(ref, path):
    """Return TEMPLATE_VERSION the publish script carries at ref (None: the tree), or None."""
    if ref is None:
        full = os.path.join(REPO, path)
        if not os.path.isfile(full):
            return None
        with open(full, encoding="utf-8") as fh:
            text = fh.read()
    else:
        shown = _git("show", f"{ref}:{path}")
        if shown.returncode != 0:
            return None
        text = shown.stdout
    m = SCRIPT_TPL_VER.search(text)
    return m.group(1) if m else None


def _template_problems(plugin, skill, base_md, changed, merge_base):
    """A dashboard asset changed but TEMPLATE_VERSION did not: a stale workspace copy then
    passes the template-version check unnoticed (D88, the bump is a check, not a habit).

    The asset is tested at its new path and, for a rename, at its old path inside the base
    skill folder, so renaming dashboard.css away with edits still counts. The base script is
    read from the base SKILL.md's folder, so a moved skill whose script git shows as added
    still compares against the version it had."""
    assets = f"plugins/{plugin}/skills/{skill}/assets/"
    base_assets = f"{posixpath.dirname(base_md)}/assets/"
    hit = []
    for status, *paths in changed:
        if status == "R100":
            continue  # a pure move changes no content
        sides = [(paths[-1], assets)]
        if status.startswith("R"):
            sides.append((paths[0], base_assets))
        hit += [p for p, prefix in sides
                if p.startswith(prefix) and p[len(prefix):] in DASHBOARD_ASSETS]
    if not hit:
        return []
    script = assets + "publish_dashboard.py"
    new = _template_version_at(None, script)
    if new is None:
        return []  # no readable constant: check_template_versions reports a missing site
    old = _template_version_at(merge_base, base_assets + "publish_dashboard.py")
    if old != new:
        return []
    return [
        f"{plugin}/{skill} changed {hit[0]} but TEMPLATE_VERSION stayed at {old} in "
        f"{script} - bump it in this commit, with the template marker and SKILL.md. "
        f"See D88, the version bump is a check, and D43, four synced version sites."
    ]


if __name__ == "__main__":
    _problems, _note = run(sys.argv[1] if len(sys.argv) > 1 else None)
    if _note:
        print(f"note: {_note}")
    if _problems:
        print(f"FAILED ({len(_problems)}):")
        for p in _problems:
            print(f"  - {p}")
        sys.exit(1)
    print("OK: every changed skill raised its version")
