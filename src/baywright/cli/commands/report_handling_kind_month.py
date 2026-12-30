"""The handling-by-month page: the handling money split by month and kind.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import handling_kind_month

KIND_HEADERS = ("MONTH", "KIND", "DOCUMENTS", "UNITS", "CHARGED")


@report_group.command("handling-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def handling_month_command(app: AppContext, csv_target: str | None) -> int:
    """How the handling money and the units moved split by month and kind."""
    found = app.read(handling_kind_month.by_month)
    rows = [
        [row.month, row.kind, str(row.documents), str(row.units), row.amount.format()]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=KIND_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": row.month,
                        "kind": row.kind,
                        "documents": row.documents,
                        "units": row.units,
                        "charged": row.amount.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no handling charge has been priced yet")
        return 0
    emit_line(render_table(KIND_HEADERS, rows))
    kinds = len({row.kind for row in found})
    month_count = len({row.month for row in found})
    total = sum(row.amount.cents for row in found)
    emit_line(f"{kinds} kinds over {month_count} months, {total / 100:.2f} charged")
    return 0
