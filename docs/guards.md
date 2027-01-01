# Guard files

The test suite checks that the files below exist and keep the listed sections.
CI and both release checks run these tests as part of the suite.

| File | What must stay | Test |
| --- | --- | --- |
| `README.md` | `## Quick start`, `## What ships today`, `## Architecture`, `## Install` | `tests/test_guards.py::test_the_readme_keeps_its_sections` |
| `docs/commands.md` | one line per command, every line a real command | `tests/test_cli_surface.py` |
| `docs/operations.md` | `## Backups`, `## Counters for monitoring`, `## Logs` | `tests/test_guards.py::test_the_runbook_keeps_its_sections` |
| `docs/architecture.md` | `## Layers`, `## The transaction boundary`, `## The ledger` | `tests/test_guards.py::test_the_architecture_page_keeps_its_sections` |
| `CONTRIBUTING.md` | `## Commits`, `## Tests`, `## Releases` | `tests/test_guards.py::test_contributing_keeps_its_sections` |
| `SECURITY.md` | `## Reporting a vulnerability` | `tests/test_guards.py::test_the_security_page_keeps_its_sections` |
| `CHANGELOG.md` | `## [Unreleased]` and at least one version heading | `tests/test_guards.py::test_the_changelog_keeps_its_headings` |
| `Makefile` | `check`, `release`, `release-dry` | `tests/test_guards.py::test_the_makefile_keeps_its_targets` |

The collected test count must meet the floor in `docs/test-count.txt`.
The check is `tests/test_guards.py::test_the_suite_does_not_shrink`.
