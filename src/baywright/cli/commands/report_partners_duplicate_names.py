"""The shared-partner page: one company on two records.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import partners_duplicate_names

EMPTY_HEADERS = ("NAME", "CODES")


@report_group.command("partners-duplicate-names")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def partners_duplicate_names_command(app: AppContext, csv_target: str | None) -> int:
    """Names two or more partners answer to, which is one company on two records."""
    found = app.read(partners_duplicate_names.names)
    rows = [[row.name, ", ".join(row.codes)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="names")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "names": [{"name": row.name, "codes": list(row.codes)} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("every partner answers to its own name")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} names are shared by more than one partner")
    return 0
