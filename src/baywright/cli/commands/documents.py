"""One way to show a document with its lines.

A receipt and an order are shown the same way: the header as one table row, a
blank line, then the lines. The difference between them is the columns and the
labels, which the caller supplies, so this module owns the shape of the output
and each document command owns only what is specific to it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TypeVar

from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table

LineT = TypeVar("LineT")


def show_document(
    app: AppContext,
    *,
    key: str,
    headers: Sequence[str],
    header_row: list[str],
    header_dict: dict[str, object],
    line_headers: Sequence[str],
    lines: Sequence[LineT],
    line_row: Callable[[LineT], list[str]],
    line_dict: Callable[[LineT], dict[str, object]],
) -> int:
    """Print a document header and its lines, or emit both as JSON."""
    if app.json_output:
        emit_json(
            {key: header_dict, "lines": [line_dict(line) for line in lines], "count": len(lines)}
        )
        return 0
    emit_line(render_table(list(headers), [header_row]))
    emit_line("")
    if lines:
        emit_line(render_table(list(line_headers), [line_row(line) for line in lines]))
    else:
        emit_line("no lines")
    return 0
