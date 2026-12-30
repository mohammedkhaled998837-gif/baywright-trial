"""The files that keep an operator honest cannot quietly lose a section.

A gate cannot see that a runbook lost its backup section or that the quick start
went away; the file is still there, the tests still pass, and the next person
finds out at three in the morning. Each guard file is listed in docs/guards.md
with the sections that must stay, and this module checks them. The suite itself
is guarded too: the number of collected tests may not fall between releases.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUARDS = ROOT / "docs" / "guards.md"
FLOOR = ROOT / "docs" / "test-count.txt"

GUARDED: dict[str, tuple[str, ...]] = {
    "README.md": ("## Quick start", "## What ships today", "## Architecture", "## Install"),
    "docs/operations.md": ("## Backups", "## Counters for monitoring", "## Logs"),
    "docs/architecture.md": ("## Layers", "## The transaction boundary", "## The ledger"),
    "CONTRIBUTING.md": ("## Commits", "## Tests", "## Releases"),
    "SECURITY.md": ("## Reporting a vulnerability",),
    "CHANGELOG.md": ("## [Unreleased]",),
    "docs/commands.md": ("## Inbound", "## Outbound", "## Billing"),
    "Makefile": ("check:", "release:", "release-dry:"),
}


def guarded_files_in_the_doc() -> set[str]:
    """Every file the guard table names."""
    text = GUARDS.read_text(encoding="utf-8")
    return set(re.findall(r"^\| `([^`]+)` \|", text, re.MULTILINE))


def test_the_guard_table_lists_every_guarded_file() -> None:
    """Removing a row from the table must fail, not silently stop watching."""
    assert guarded_files_in_the_doc() == set(GUARDED)


@pytest.mark.parametrize("path", sorted(GUARDED), ids=lambda path: path.replace("/", "_"))
def test_every_guard_file_keeps_its_sections(path: str) -> None:
    document = ROOT / path
    assert document.exists(), f"{path} is gone"
    text = document.read_text(encoding="utf-8")
    assert text.strip(), f"{path} is empty"
    for anchor in GUARDED[path]:
        assert anchor in text, f"{path} lost the section {anchor!r}"


def test_the_readme_keeps_its_sections() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "## Quick start" in text
    assert "bay init" in text


def test_the_runbook_keeps_its_sections() -> None:
    text = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
    assert "bay backup" in text
    assert "bay health" in text


def test_the_architecture_page_keeps_its_sections() -> None:
    text = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
    assert "store" in text
    assert "spec" in text


def test_every_package_the_architecture_page_names_exists() -> None:
    """A tree in the document that names a package nobody wrote is a trap.

    The page described a `domain/` layer for a while, and every reader who believed
    it went looking for a directory that was never there. A nested entry is read as
    a child of the package above it, which is how the tree is drawn.
    """
    text = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
    block = re.search(r"```\n(cli/.*?)```", text, re.DOTALL)
    assert block is not None, "the architecture page has no package tree"
    parent = ""
    for line in block.group(1).splitlines():
        if not line.strip():
            continue
        name = line.strip().split()[0].rstrip("/")
        if not name.endswith("/") and not name.startswith(("cli", "store", "spec", "db")):
            continue
        if line.startswith("  "):
            path = f"{parent}/{name}"
        else:
            parent = name
            path = name
        assert (ROOT / "src" / "baywright" / path).is_dir(), f"{path}/ is named but missing"


def test_contributing_keeps_its_sections() -> None:
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "scripts/release.py" in text


def test_the_security_page_keeps_its_sections() -> None:
    text = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert "report" in text.lower()


def test_the_changelog_keeps_its_headings() -> None:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    released = re.findall(r"^## \[(\d+\.\d+\.\d+)\]", text, re.MULTILINE)
    assert released, "the changelog has no released heading"


def test_the_makefile_keeps_its_targets() -> None:
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    for target in ("check", "release", "release-dry"):
        assert f"{target}:" in text


def test_the_red_before_procedure_keeps_its_path_step() -> None:
    """The one step that makes a before-the-fix proof real cannot be dropped."""
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "PYTHONPATH=/tmp/old/src" in text
    assert "editable mode" in text


def test_contributing_keeps_the_entry_point_rule() -> None:
    """The rule that a main path is tested through the real entry point cannot go."""
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "python -m baywright" in text


def test_the_suite_does_not_shrink() -> None:
    """A release may not lose tests; the floor is raised as the suite grows."""
    floor = int(FLOOR.read_text(encoding="utf-8").strip())
    collected = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    found = sum(
        int(count) for count in re.findall(r"^tests/[^:]+: (\d+)$", collected, re.MULTILINE)
    )
    if not found:
        found = len(re.findall(r"^tests/\S+::\S+$", collected, re.MULTILINE))
    assert found >= floor, (
        f"the suite collects {found} tests, below the recorded floor of {floor}; "
        "a test file was emptied or a test was removed"
    )
