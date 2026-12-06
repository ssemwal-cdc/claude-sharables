#!/usr/bin/env python3
"""Exercise check_version_bump.run() against throwaway git repos. Stdlib only.

Each case builds its own repo with a main branch and a feature branch, so this
does not depend on this repo's history (CI checkouts are shallow).
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_version_bump as cvb  # noqa: E402


def _sh(repo, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
        cwd=repo, check=True, capture_output=True,
    )


def _skill_md(repo, plugin, skill, version, body="body"):
    d = os.path.join(repo, "plugins", plugin, "skills", skill)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8") as fh:
        fh.write(f"---\nname: {skill}\n---\n\n**Skill version {version} — 2026-09-24.**\n\n{body}\n"
                 + "".join(f"line {i}\n" for i in range(20)))


def _write(repo, rel, text):
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _asset(repo, skill_dir, text):
    _write(repo, os.path.join(skill_dir, "assets", "a.txt"),
           text + "\n" + "".join(f"asset {i}\n" for i in range(20)))


def _clear_readonly(func, path, _exc):
    """rmtree's failure hook. Git writes its object files read-only, and Windows will not
    unlink a read-only file, so clear the write-protect bit and retry the call that failed."""
    os.chmod(path, os.stat(path).st_mode | stat.S_IWRITE)
    func(path)


def _rmtree(path):
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_clear_readonly)  # onerror is deprecated from 3.12
    else:
        shutil.rmtree(path, onerror=_clear_readonly)


def _case(feature, base=None):
    """Base: plugin p, skill s at version 3, plus base(repo). Apply feature(repo) on a
    branch, run the check."""
    repo = tempfile.mkdtemp()
    try:
        _sh(repo, "init", "-q", "-b", "main")
        _skill_md(repo, "p", "s", 3)
        _asset(repo, "plugins/p/skills/s", "base")
        if base:
            base(repo)
        _sh(repo, "add", "-A")
        _sh(repo, "commit", "-q", "-m", "base")
        _sh(repo, "checkout", "-q", "-b", "feat")
        feature(repo)
        _sh(repo, "add", "-A")
        _sh(repo, "commit", "-q", "-m", "feat")
        cvb.REPO = repo
        problems, note = cvb.run("main")
        assert not note, note
        return problems
    finally:
        _rmtree(repo)


def _mv(repo, src, dst):
    _sh(repo, "mv", src, dst)


def rename_skill(version):
    def f(repo):
        _mv(repo, "plugins/p/skills/s", "plugins/p/skills/s2")
        _skill_md(repo, "p", "s2", version, body="changed")
    return f


def rename_plugin(version):
    def f(repo):
        _mv(repo, "plugins/p", "plugins/p2")
        _skill_md(repo, "p2", "s", version, body="changed")
    return f


def new_skill(version):
    return lambda repo: _skill_md(repo, "p", "fresh", version)


def in_place(version):
    return lambda repo: _skill_md(repo, "p", "s", version, body="changed")


def rename_plugin_asset_only(repo):
    _mv(repo, "plugins/p", "plugins/p2")  # SKILL.md moves as R100
    _asset(repo, "plugins/p2/skills/s", "changed")


def delete_skill(repo):
    _sh(repo, "rm", "-q", "-r", "plugins/p/skills/s")


def retired_skill(repo):  # base: a skill outside plugins/*/skills/*
    _skill_md(repo, "p", "r", 3)
    os.rename(os.path.join(repo, "plugins/p/skills/r"), os.path.join(repo, "actionable-retired"))


def move_in_retired(repo):
    _mv(repo, "actionable-retired", "plugins/p/skills/r")


def dashboard_base(repo):  # base: the skill ships a dashboard, its template at v24
    _write(repo, "plugins/p/skills/s/assets/publish_dashboard.py", 'TEMPLATE_VERSION = "v24"\n')
    _write(repo, "plugins/p/skills/s/assets/dashboard.css", "body { margin: 0; }\n")


def dashboard_css_no_template_bump(repo):
    _write(repo, "plugins/p/skills/s/assets/dashboard.css", "body { margin: 8px; }\n")
    _skill_md(repo, "p", "s", 4, body="changed")  # the skill bump the check already requires


def dashboard_css_template_bump(repo):
    dashboard_css_no_template_bump(repo)
    _write(repo, "plugins/p/skills/s/assets/publish_dashboard.py", 'TEMPLATE_VERSION = "v25"\n')


def _names(want, problems):
    """A substring must appear in the problems joined. A tuple (scope, subject) must appear
    together in one problem, so the subject is checked against the scope it belongs to."""
    if isinstance(want, str):
        return want in " ".join(problems)
    return any(all(part in msg for part in want) for msg in problems)


# want_problem: False, True, a substring the problems must contain, or a tuple of parts one problem must contain
CASES = [
    ("a skill dir renamed + changed, no bump", rename_skill(3), "p/s -> p/s2 changed"),
    ("b skill dir renamed + changed, bumped", rename_skill(4), False),
    ("c plugin dir renamed + changed, no bump", rename_plugin(3), True),
    ("c' plugin dir renamed + changed, bumped", rename_plugin(4), False),
    ("d new skill at v1", new_skill(1), False),
    ("e new skill at v2", new_skill(2), "rename git could not detect"),
    ("f in-place change, no bump", in_place(3), True),
    ("f in-place change, bumped", in_place(4), False),
    ("g R100 plugin rename, only an asset changed, no bump", rename_plugin_asset_only, "p/s -> p2/s"),
    ("h skill deleted", delete_skill, False),
    ("i skill moved in from outside plugins/*/skills/*, no bump", move_in_retired,
     "actionable-retired/SKILL.md -> p/r changed", retired_skill),
    ("j dashboard asset changed, skill bumped, TEMPLATE_VERSION not bumped", dashboard_css_no_template_bump,
     ("p/s", "TEMPLATE_VERSION"), dashboard_base),
    ("k dashboard asset changed, skill and TEMPLATE_VERSION bumped", dashboard_css_template_bump,
     False, dashboard_base),
]

if __name__ == "__main__":
    failed, errors = [], []
    for name, feature, want_problem, *base in CASES:
        try:
            problems = _case(feature, *base)
        except Exception as e:  # a crash in run() is an ERROR line, never a FAIL: red-run counts only FAIL lines as red
            errors.append(f"{name}: raised {e!r}")
            continue
        ok = bool(problems) == bool(want_problem) and (
            not isinstance(want_problem, (str, tuple)) or _names(want_problem, problems))
        if not ok:
            failed.append(f"{name}: want problem={want_problem}, got {problems}")
    for line in failed:
        print(f"FAIL: {line}")
    for line in errors:
        print(f"ERROR: {line}")
    if failed or errors:
        print(f"FAILED {len(failed) + len(errors)} of {len(CASES)} version-bump cases")
        sys.exit(1)
    print(f"OK: {len(CASES)} version-bump cases")
