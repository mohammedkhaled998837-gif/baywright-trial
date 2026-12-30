"""The version the tool prints is the version that was tagged and released."""

from __future__ import annotations

import re
from pathlib import Path

from baywright import __version__

ROOT = Path(__file__).resolve().parents[1]
RELEASE = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", re.MULTILINE)
PYPROJECT_VERSION = re.compile(r'^version = "(\d+\.\d+\.\d+)"$', re.MULTILINE)


def releases() -> list[str]:
    """Every released version the changelog lists, newest first."""
    return RELEASE.findall((ROOT / "CHANGELOG.md").read_text())


def test_the_package_version_matches_the_build_metadata() -> None:
    declared = PYPROJECT_VERSION.search((ROOT / "pyproject.toml").read_text())
    assert declared is not None
    assert declared.group(1) == __version__


def test_the_package_version_is_the_latest_release_in_the_changelog() -> None:
    listed = releases()
    assert listed, "the changelog lists no release"
    assert listed[0] == __version__


def test_every_release_is_listed_once_and_newest_first() -> None:
    listed = releases()
    assert len(listed) == len(set(listed)), "a release is listed twice"
    ordered = sorted(listed, key=lambda part: [int(n) for n in part.split(".")], reverse=True)
    assert listed == ordered
