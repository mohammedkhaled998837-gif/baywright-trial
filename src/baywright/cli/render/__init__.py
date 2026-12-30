"""Output rendering: tables for people, JSON for programs."""

from baywright.cli.render.csvout import emit_csv
from baywright.cli.render.listing import (
    emit_outcome,
    emit_record,
    emit_records,
)
from baywright.cli.render.output import emit_json, emit_line
from baywright.cli.render.table import render_table

__all__ = [
    "emit_csv",
    "emit_json",
    "emit_line",
    "emit_outcome",
    "emit_record",
    "emit_records",
    "render_table",
]
