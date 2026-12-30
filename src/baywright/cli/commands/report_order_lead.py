"""The order-notice page: how much notice each order gave.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import order_lead

NOTICE_HEADERS = ("NOTICE", "ORDERS", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("order-lead")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def order_lead_command(app: AppContext, csv_target: str | None) -> int:
    """How much notice each order gave between being placed and the day it was asked for."""
    found = app.read(order_lead.bands)
    rows = [[row.band, str(row.orders), _percent(share)] for row, share in found]
    if csv_target is not None:
        return emit_csv(headers=NOTICE_HEADERS, rows=rows, target=csv_target, label="bands")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bands": [
                    {
                        "band": row.band,
                        "orders": row.orders,
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no order has been asked for a day yet")
        return 0
    emit_line(render_table(NOTICE_HEADERS, rows))
    short = app.read(order_lead.short_notice)
    emit_line(f"{len(found)} bands, {short} orders were asked for within a day")
    return 0
