# Guard files

Files whose job is to keep an operator honest - the runbook, the command
reference, the quick start, the changelog. Losing a section of one of these is
invisible to the gates, so each is watched by a test that fails when the file is
missing or a section disappears.

| File | What must stay | Test |
| --- | --- | --- |
| `README.md` | `## Quick start`, `## What ships today`, `## Architecture`, `## Install` | `tests/test_guards.py::test_the_readme_keeps_its_sections` |
| `docs/commands.md` | one line per command, every line a real command | `tests/test_cli_surface.py` |
| `docs/operations.md` | `## Backups`, `## Counters for monitoring`, `## Logs` | `tests/test_guards.py::test_the_runbook_keeps_its_sections` |
| `docs/architecture.md` | `## Layers`, `## The transaction boundary`, `## The ledger` | `tests/test_guards.py::test_the_architecture_page_keeps_its_sections` |
| `CONTRIBUTING.md` | `## Commits`, `## Tests`, `## Releases` | `tests/test_guards.py::test_contributing_keeps_its_sections` |
| `SECURITY.md` | how to report a problem, and what the build enforces | `tests/test_guards.py::test_the_security_page_keeps_its_sections` |
| `CHANGELOG.md` | `## [Unreleased]`, and every released heading | `tests/test_guards.py::test_the_changelog_keeps_its_headings` |
| `Makefile` | `check`, `release`, `release-dry` | `tests/test_guards.py::test_the_makefile_keeps_its_targets` |

The number of tests collected is also a guard: it may not fall between releases.
`docs/test-count.txt` holds the recorded floor, and
`tests/test_guards.py::test_the_suite_does_not_shrink` fails when the suite
collects fewer tests than that, unless the changelog explains that cases were
folded into a parametrized test.
