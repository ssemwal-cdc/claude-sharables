# Compliance scorecard

Rewritten in place on each run by compliance-check.

| Group | Score | Gold standard | Gap | Source |
| --- | --- | --- | --- | --- |
| layout | in shape | in shape |  | none cited |
| design | out | in shape |  | none cited |
| design: screens named | gap | in shape | no .claude/shoot.json | none cited |
| design: sizes named | gap | in shape | no .claude/shoot.json | none cited |
| design: themes named | gap | in shape | no .claude/shoot.json | none cited |
| design: screenshot command | gap | in shape | none found | none cited |
| design: token file | gap | in shape | no tokens file | none cited |
| design: ui copy | known gap | in shape | CI's STE step reads Markdown only, so 4 UI file(s) get no sentence, bloat or double-negative check | none cited |
| playwright | in shape | in shape | no apt step | none cited |
| ios | n/a | in shape | no iOS app | no project.yml for iOS, no .xcodeproj |
| words | in shape | in shape |  | none cited |
| supersede | in shape | in shape | 3 file(s) read | none cited |
| restates | in shape | in shape | 3 file(s) read | none cited |
| lanecap | in shape | in shape | 1 brief or plan file(s) read | none cited |
| hooks | n/a | in shape | no settings.json in the clone | none cited |
| STE lint on UI files | partial | in shape | UI text the lint does not read: known gap, no UI linter | lint/ui_suffixes.py |

## Notes

- glossary read at dfab6b9 of claude-settings
