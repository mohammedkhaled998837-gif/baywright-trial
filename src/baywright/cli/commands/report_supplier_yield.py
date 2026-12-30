"""The supplier-yield page: what each supplier's deliveries cost to handle.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import supplier_yield

SUPPLIER_HEADERS = ("SUPPLIER", "DOCUMENTS", "UNITS", "CHARGED", "EACH")


@report_group.command("supplier-yield")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def supplier_yield_command(app: AppContext, csv_target: str | None) -> int:
    """What each supplier's deliveries cost the warehouse to receive."""
    found = app.read(supplier_yield.by_supplier)
    rows = [
        [
            entry.supplier,
            str(entry.documents),
            str(entry.quantity_milli // 1000),
            entry.amount.format(),
            entry.average.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SUPPLIER_HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "suppliers": [
                    {
                        "supplier": entry.supplier,
                        "documents": entry.documents,
                        "units": entry.quantity_milli // 1000,
                        "charged": entry.amount.format(),
                        "each": entry.average.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no delivery has been charged for yet")
        return 0
    emit_line(render_table(SUPPLIER_HEADERS, rows))
    dearest = found[0]
    emit_line(
        f"{len(found)} suppliers, the dearest is {dearest.supplier} at {dearest.average.format()} "
        f"a delivery"
    )
    return 0
