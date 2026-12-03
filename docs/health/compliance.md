# Compliance scorecard

Rewritten in place on each run by compliance-check.

| Group | Score | Gold standard | Gap | Source |
| --- | --- | --- | --- | --- |
| layout | not rolled out | in shape | (no .claude/layout-extras.json with rolled-out: true); 14 preview finding(s) | none cited |
| layout: preview folder actionable-retired/ | finding | in shape | neither a layout kind nor an extra | none cited |
| layout: preview folder decisions/ | finding | in shape | neither a layout kind nor an extra (legacy home of decisions, moves to docs/decisions) | none cited |
| layout: preview folder findings/ | finding | in shape | neither a layout kind nor an extra | none cited |
| layout: preview folder gaps/ | finding | in shape | neither a layout kind nor an extra | none cited |
| layout: preview folder plugins/ | finding | in shape | neither a layout kind nor an extra | none cited |
| layout: preview folder scripts/ | finding | in shape | neither a layout kind nor an extra | none cited |
| layout: preview missing core kind agents-md | finding | in shape | AGENTS.md | none cited |
| layout: preview missing core kind rules | finding | in shape | .claude/rules | none cited |
| layout: preview missing core kind decisions | finding | in shape | docs/decisions | none cited |
| layout: preview missing core kind debts | finding | in shape | docs/debts | none cited |
| layout: preview missing core kind debt-notes | finding | in shape | docs/debts/notes.md | none cited |
| layout: preview missing core kind plans | finding | in shape | docs/plans | none cited |
| layout: preview missing core kind specs | finding | in shape | docs/specs | none cited |
| layout: preview missing core kind todo | finding | in shape | docs/todo.md | none cited |
| design | out | in shape |  | none cited |
| design: screens named | gap | in shape | no .claude/shoot.json | none cited |
| design: sizes named | gap | in shape | no .claude/shoot.json | none cited |
| design: themes named | gap | in shape | no .claude/shoot.json | none cited |
| design: screenshot command | gap | in shape | none found | none cited |
| design: token file | gap | in shape | no tokens file | none cited |
| design: ui copy | known gap | in shape | CI's STE step reads Markdown only, so 6 UI file(s) get no sentence, bloat or double-negative check | none cited |
| playwright | out | in shape | 1 install(s) run apt; use actions/playwright-setup | none cited |
| playwright: apt install | finding | in shape | .github/workflows/validate.yml:86: npx playwright install --with-deps chromium | none cited |
| words | in shape | in shape |  | none cited |
| supersede | in shape | in shape | 1 file(s) read | none cited |
| restates | in shape | in shape | 1 file(s) read | none cited |
| lanecap | in shape | in shape | 0 brief or plan file(s) read | none cited |
| hooks | n/a | in shape | no settings.json in the clone | none cited |
| ios | n/a | in shape | no iOS app | no project.yml for iOS, no .xcodeproj |
| STE lint on UI files | partial | in shape | UI text the lint does not read: known gap, no UI linter | lint/ui_suffixes.py |

## Notes

- glossary read at 21b3c7b of claude-settings
