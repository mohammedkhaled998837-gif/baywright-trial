"""A small fixed-width table renderer.

Columns are left-aligned and sized to their content, which keeps a terminal
listing readable without pulling a terminal-UI dependency into the data path.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

MIN_WIDTH: Final[int] = 3
GAP: Final[str] = "  "


def render_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """Render ``rows`` under ``headers``, one line per row, no trailing blank line."""
    if not headers:
        return ""
    width = len(headers)
    for row in rows:
        if len(row) != width:
            raise ValueError(f"row has {len(row)} cells but the table has {width} columns")
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    lines = [GAP.join(header.ljust(widths[i]) for i, header in enumerate(headers)).rstrip()]
    lines.append(GAP.join("-" * widths[i] for i in range(width)))
    lines.extend(
        GAP.join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip() for row in rows
    )
    return "\n".join(lines)
