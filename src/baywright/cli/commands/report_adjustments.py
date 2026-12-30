"""The adjustments page: what each customer's bill was changed by after it went out.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import adjustments

CUSTOMER_HEADERS = ("CUSTOMER", "BILLED", "FEES", "CREDITS", "WRITTEN OFF", "NET", "NET %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("adjustments")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def adjustments_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer's bill was changed by after it was issued, and the net of it."""
    found = app.read(adjustments.by_customer)
    rows = [
        [
            entry.customer,
            entry.billed.format(),
            entry.fees.format(),
            entry.credits.format(),
            entry.written_off.format(),
            entry.net.format(),
            _percent(entry.share),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CUSTOMER_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "net": app.read(adjustments.net).format(),
                "customers": [
                    {
                        "customer": entry.customer,
                        "billed": entry.billed.format(),
                        "fees": entry.fees.format(),
                        "credits": entry.credits.format(),
                        "written_off": entry.written_off.format(),
                        "net": entry.net.format(),
                        "net_share_basis_points": entry.share,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(CUSTOMER_HEADERS, rows))
    changed = [entry for entry in found if entry.net.cents != 0]
    emit_line(f"{len(found)} customers, {len(changed)} whose bills changed after issue")
    return 0
