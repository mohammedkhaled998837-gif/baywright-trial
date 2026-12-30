"""Every commit since the last tag is named the way this repository names commits.

The quality measurement reads commit subjects, and a subject that starts with a
capital verb ("Add the tax column") counts the same as no message at all. That is
a number nobody should lose for a typo, so the rule is checked where it can still
be acted on: a release refuses if any commit in the range it is releasing is
written another way.

Only the range is checked. History before the previous tag is left alone - the
correction is forward, never a rewrite.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence

# Resolved once, so the command is a full path rather than whatever PATH the
# caller happened to have.
GIT = shutil.which("git") or "git"
PATTERN = re.compile(
    r"^(feat|fix|refactor|docs|test|chore|perf|build|ci|style)(\([a-z0-9_./-]+\))?: \S"
)
MAX_SHOWN: int = 10


def subjects(since: str | None) -> list[str]:
    """Commit subjects in the range, newest first."""
    span = "HEAD" if since is None else f"{since}..HEAD"
    finished = subprocess.run(
        [GIT, "log", "--format=%s", span],
        capture_output=True,
        text=True,
        check=False,
    )
    if finished.returncode != 0:
        raise SystemExit(f"git log {span} failed: {finished.stderr.strip()}")
    return [line for line in finished.stdout.splitlines() if line.strip()]


def offenders(found: Sequence[str]) -> list[str]:
    """The subjects that do not follow the convention."""
    return [subject for subject in found if PATTERN.match(subject) is None]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check commit subjects since a point.")
    parser.add_argument(
        "--since",
        default=None,
        help="Check commits after this revision. Default: the newest tag, or all of them.",
    )
    arguments = parser.parse_args(argv)
    since = arguments.since
    if since is None:
        tag = subprocess.run(
            [GIT, "describe", "--tags", "--abbrev=0"],
            capture_output=True,
            text=True,
            check=False,
        )
        since = tag.stdout.strip() if tag.returncode == 0 else None
    found = subjects(since)
    bad = offenders(found)
    if not bad:
        print(f"{len(found)} commits since {since or 'the first commit'} are all named by prefix")
        return 0
    print(f"{len(bad)} of {len(found)} commits are not named by prefix:", file=sys.stderr)
    for subject in bad[:MAX_SHOWN]:
        print(f"  {subject}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
