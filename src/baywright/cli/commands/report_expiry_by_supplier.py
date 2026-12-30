"""
The expiry page by supplier: whose stock is about to go off.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import expiry_by_supplier, expiry_soon

HEADERS = ("SUPPLIER", "LOTS", "QUANTITY", "SOONEST")


@report_group.command("expiry-by-supplier")
@click.option(
    "--days",
    "days",
    type=int,
    default=expiry_soon.DEFAULT_DAYS,
    show_default=True,
    help="How far ahead to look, in days.",
)
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to count from, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def expiry_by_supplier_command(
    app: AppContext, days: int, as_of: str | None, csv_target: str | None
) -> int:
    """Which supplier's stock expires inside the window, soonest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(expiry_by_supplier.report, as_of=day, within_days=days)
    rows = [
        [
            supplier.supplier,
            str(supplier.lots),
            supplier.quantity.format(),
            supplier.soonest.isoformat(),
        ]
        for supplier in found.suppliers
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "within_days": found.within_days,
                "quantity": found.quantity.format(),
                "suppliers": [
                    {
                        "supplier": supplier.supplier,
                        "lots": supplier.lots,
                        "quantity": supplier.quantity.format(),
                        "soonest": supplier.soonest.isoformat(),
                    }
                    for supplier in found.suppliers
                ],
            }
        )
        return 0
    if not found.suppliers:
        emit_line(f"nothing expires in the next {found.within_days} days")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.suppliers)} suppliers with stock expiring in {found.within_days} days, "
        f"{found.quantity.format()} in total"
    )
    return 0
