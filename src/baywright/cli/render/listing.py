"""Rendering one record or a page of records, the same way in every command.

Every master-data command answers the same two questions: a single record, or a
page of them. The answer is JSON when the caller asked for it and a table
otherwise, with an empty page saying so in words. Keeping that decision here
means a new command cannot invent a different JSON shape or a different empty
message, and the operator sees one output convention across the tool.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TypeVar

from baywright.cli.context import AppContext
from baywright.cli.render.output import emit_json, emit_line
from baywright.cli.render.table import render_table

Record = TypeVar("Record")

Row = Callable[[Record], list[str]]
AsDict = Callable[[Record], dict[str, object]]


def emit_record(
    app: AppContext,
    record: Record,
    *,
    headers: Sequence[str],
    row: Row[Record],
    as_dict: AsDict[Record],
) -> None:
    """Emit one record: its whole object as JSON, or a one-row table."""
    if app.json_output:
        emit_json(as_dict(record))
    else:
        emit_line(render_table(list(headers), [row(record)]))


def emit_records(
    app: AppContext,
    records: Sequence[Record],
    *,
    key: str,
    headers: Sequence[str],
    row: Row[Record],
    as_dict: AsDict[Record],
    empty: str,
) -> None:
    """Emit a page of records under a named JSON key, or a table with a header row."""
    if app.json_output:
        emit_json({key: [as_dict(record) for record in records], "count": len(records)})
    elif records:
        emit_line(render_table(list(headers), [row(record) for record in records]))
        if app.take_truncation():
            emit_line("results truncated at the requested page size")
    else:
        emit_line(empty)


def emit_outcome(app: AppContext, record: Record, *, message: str, as_dict: AsDict[Record]) -> None:
    """Emit the record a command just created or changed, or a sentence about it.

    A creation has no table worth printing: one row repeated back says less than
    a sentence naming what happened. The JSON output still carries the whole
    record, because a script needs the identifier it just created.
    """
    if app.json_output:
        emit_json(as_dict(record))
    else:
        emit_line(message)
