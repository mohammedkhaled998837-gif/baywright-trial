"""The line-share page: what part of a month's money each source of charge is.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import bill_line_share

LINE_HEADERS = ("MONTH", "SOURCE", "LINES", "CHARGED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("bill-line-share")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def bill_line_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of a month's bill lines, and of its money, each source of charge is."""
    found = app.read(bill_line_share.by_source)
    rows = [
        [row.month, row.source, str(row.lines), row.amount.format(), _percent(share)]
        for row, share in found
    ]
    if csv_target is not None:
        return emit_csv(headers=LINE_HEADERS, rows=rows, target=csv_target, label="sources")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "sources": [
                    {
                        "month": row.month,
                        "source": row.source,
                        "lines": row.lines,
                        "charged": row.amount.format(),
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(LINE_HEADERS, rows))
    most = max(found, key=lambda pair: pair[0].lines)[0]
    emit_line(f"{len(found)} rows, {most.source} needs the most lines at {most.lines}")
    return 0
