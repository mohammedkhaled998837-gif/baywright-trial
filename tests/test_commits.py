"""Commit names: the rule the quality measurement reads, checked where it can be fixed.

The score counts commits that begin with a known prefix, and a subject written
"Add the tax column" counts as if it had no message at all. That number is worth
protecting, and the only place a commit name can still be changed is before it is
released - so the check runs as a release gate over the range being released.
"""

from __future__ import annotations

from collections.abc import Sequence

import pytest
from scripts import check_commits, release

GOOD = (
    "feat: a storage tariff can be priced in blocks",
    "fix(cli): the invoice list counted zero lines",
    "refactor(store/billing): one rounding helper",
    "docs: name the release script as the way a tag is made",
    "test: run every main path through the entry point",
    "chore(release): 0.11.0",
    "ci: print the duplication figures",
)
BAD = (
    "Add the tax column",
    "Drop the unused helper",
    "release: 0.10.0 with the error log",
    "feat a tariff without a colon",
    "Feat: a capital letter",
    "wip",
)


@pytest.mark.parametrize("subject", GOOD)
def test_a_named_commit_is_accepted(subject: str) -> None:
    assert check_commits.PATTERN.match(subject) is not None


@pytest.mark.parametrize("subject", BAD)
def test_an_unnamed_commit_is_refused(subject: str) -> None:
    assert check_commits.PATTERN.match(subject) is None


def test_only_the_offenders_are_reported() -> None:
    found = ["feat: one", "Add two", "fix: three"]
    assert check_commits.offenders(found) == ["Add two"]


def test_the_release_range_is_named_by_prefix() -> None:
    """The commits since the last tag are the ones the next release will name."""
    assert check_commits.main([]) == 0


def test_the_check_is_a_release_gate() -> None:
    """A rule with no consumer is a comment; this one stops a tag."""
    gates = release.other_gates()
    names = [gate.name for gate in gates]
    assert "commits" in names
    gate = next(gate for gate in gates if gate.name == "commits")
    assert gate.command[-1].endswith("check_commits.py")


def test_a_bad_subject_stops_the_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    """The gate refuses, rather than printing and passing."""

    def subjects(since: str | None) -> Sequence[str]:
        return ["feat: fine", "Add a column"]

    monkeypatch.setattr(check_commits, "subjects", subjects)
    assert check_commits.main(["--since", "HEAD~2"]) == 1
