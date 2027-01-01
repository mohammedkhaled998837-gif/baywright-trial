"""Write a report in the first format requested by the caller."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from baywright.cli.context import AppContext
from baywright.cli.render.csvout import emit_csv
from baywright.cli.render.output import emit_json, emit_line
from baywright.cli.render.table import render_table


def percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal."""
    return f"{basis_points / 100:.1f}"


def format_cents(cents: int) -> str:
    """Render a report total, which may exceed the limit for a single charge."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"


def emit_report(
    app: AppContext,
    *,
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    target: str | None,
    label: str,
    document: Mapping[str, object] | Callable[[], object],
    empty: str | None,
    closing: str | Sequence[str] | Callable[[], str | Sequence[str]] = (),
) -> int:
    """Defer extra reads for JSON and summaries that need a first row.

    A report without an empty sentence always prints its table.
    """
    if target is not None:
        return emit_csv(headers=headers, rows=rows, target=target, label=label)
    if app.json_output:
        emit_json(document() if callable(document) else document)
        return 0
    if not rows and empty is not None:
        emit_line(empty)
        return 0
    emit_line(render_table(headers, rows))
    lines = closing() if callable(closing) else closing
    if isinstance(lines, str):
        emit_line(lines)
    else:
        for line in lines:
            emit_line(line)
    return 0
