"""The invoice-size page: how the billed money is spread over the size of a bill."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
from baywright.store import invoice_size


@report_group.command("invoice-size")
@CSV_OPTION
@click.pass_obj
def invoice_size_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills fall in each band of size, and what each band is worth."""
    found = app.read(invoice_size.bands)

    def closing() -> str:
        bills = sum(band.bills for band in found)
        charged = sum(band.amount.cents for band in found)
        biggest = max(found, key=lambda band: band.amount.cents)
        return (
            f"{bills} bills worth {format_cents(charged)}, most of it in the {biggest.label} band"
        )

    return emit_report(
        app,
        headers=("SIZE", "BILLS", "CHARGED"),
        rows=[[band.label, str(band.bills), band.amount.format()] for band in found],
        target=csv_target,
        label="bands",
        document=lambda: {
            "count": len(found),
            "bands": [
                {"size": band.label, "bills": band.bills, "charged": band.amount.format()}
                for band in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
