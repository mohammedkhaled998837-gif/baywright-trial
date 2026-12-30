"""The bill-lines page: the single charges that carry the money on a bill.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import bill_lines

LINE_HEADERS = ("INVOICE", "CUSTOMER", "KIND", "AMOUNT", "BILL TOTAL", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


def _cells(line: bill_lines.BigLine) -> list[str]:
    """One rendered row."""
    return [
        line.invoice,
        line.customer,
        line.kind,
        line.amount.format(),
        line.subtotal.format(),
        _percent(line.share),
    ]


@report_group.command("bill-lines")
@click.option(
    "--limit",
    type=click.IntRange(1, 100),
    default=10,
    show_default=True,
    help="How many of the largest lines to list.",
)
@click.option(
    "--dominating",
    "dominating",
    is_flag=True,
    help="Only the lines that are half their bill or more.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def bill_lines_command(
    app: AppContext, limit: int, dominating: bool, csv_target: str | None
) -> int:
    """The largest single charges on the live bills, and the part of each bill they are."""
    if dominating:
        found = app.read(bill_lines.dominated)
    else:
        found = app.read(bill_lines.largest, limit=limit)
    rows = [_cells(line) for line in found]
    if csv_target is not None:
        return emit_csv(headers=LINE_HEADERS, rows=rows, target=csv_target, label="lines")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "lines": [
                    {
                        "invoice": line.invoice,
                        "customer": line.customer,
                        "kind": line.kind,
                        "amount": line.amount.format(),
                        "subtotal": line.subtotal.format(),
                        "share_basis_points": line.share,
                    }
                    for line in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill carries a line yet")
        return 0
    emit_line(render_table(LINE_HEADERS, rows))
    biggest = found[0]
    emit_line(
        f"{len(found)} lines, the largest is {biggest.amount.format()} on "
        f"{biggest.invoice} ({_percent(biggest.share)}% of it)"
    )
    return 0
