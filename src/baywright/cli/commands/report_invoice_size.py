"""The invoice-size page: how the billed money is spread over the size of a bill.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import invoice_size

SIZE_HEADERS = ("SIZE", "BILLS", "CHARGED")


@report_group.command("invoice-size")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def invoice_size_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills fall in each band of size, and what each band is worth."""
    found = app.read(invoice_size.bands)
    rows = [[band.label, str(band.bills), band.amount.format()] for band in found]
    if csv_target is not None:
        return emit_csv(headers=SIZE_HEADERS, rows=rows, target=csv_target, label="bands")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bands": [
                    {"size": band.label, "bills": band.bills, "charged": band.amount.format()}
                    for band in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(SIZE_HEADERS, rows))
    bills = sum(band.bills for band in found)
    charged = sum(band.amount.cents for band in found)
    biggest = max(found, key=lambda band: band.amount.cents)
    emit_line(f"{bills} bills worth {_money(charged)}, most of it in the {biggest.label} band")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
