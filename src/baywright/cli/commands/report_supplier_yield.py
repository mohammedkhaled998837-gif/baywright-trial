"""The supplier-yield page: what each supplier's deliveries cost to handle."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import supplier_yield


@report_group.command("supplier-yield")
@CSV_OPTION
@click.pass_obj
def supplier_yield_command(app: AppContext, csv_target: str | None) -> int:
    """What each supplier's deliveries cost the warehouse to receive."""
    found = app.read(supplier_yield.by_supplier)

    def closing() -> str:
        dearest = found[0]
        return (
            f"{len(found)} suppliers, "
            f"the dearest is {dearest.supplier} at {dearest.average.format()} "
            f"a delivery"
        )

    return emit_report(
        app,
        headers=("SUPPLIER", "DOCUMENTS", "UNITS", "CHARGED", "EACH"),
        rows=[
            [
                entry.supplier,
                str(entry.documents),
                str(entry.quantity_milli // 1000),
                entry.amount.format(),
                entry.average.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="suppliers",
        document=lambda: {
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
        },
        empty="no delivery has been charged for yet",
        closing=closing,
    )
