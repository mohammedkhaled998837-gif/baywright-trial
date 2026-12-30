"""Sending a report's rows to a CSV file, or to stdout when the target is ``-``.

Every money report already builds the rows a table prints. This writes the same rows
through the shared CSV writer, so a file opened in a spreadsheet has the same numbers as
the table on the screen and the same header names as every other file this program writes.

A file is written whole and then reported by its row count: a half-written file that looks
complete is worse than no file, and the count is the one thing a person can check against
the table without opening it.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

from baywright.cli.render.output import emit_line
from baywright.csvio import write_csv
from baywright.iofiles import write_text


def emit_csv(
    *, headers: Sequence[str], rows: Sequence[Sequence[str]], target: str, label: str
) -> int:
    """Write the rows as CSV to ``target`` (a path, or ``-`` for stdout) and say how many."""
    text = write_csv(headers, rows)
    if target == "-":
        sys.stdout.write(text)
        return 0
    path = write_text(Path(target), text)
    emit_line(f"wrote {len(rows)} rows of {label} to {path}")
    return 0
