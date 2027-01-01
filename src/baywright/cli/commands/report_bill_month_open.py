"""The month-open page: what is still owed from each month the warehouse billed for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents, percent
from baywright.store import bill_month_open


@report_group.command("bill-month-open")
@CSV_OPTION
@click.pass_obj
def bill_month_open_command(app: AppContext, csv_target: str | None) -> int:
    """What each month of billing still owes, oldest month first."""
    found = app.read(bill_month_open.by_month)

    held = any(r.held_money.cents for r in found)

    def closing() -> str:
        owed = sum(entry.open.cents for entry in found)
        return f"{len(found)} months, {format_cents(owed)} still owed from them"

    return emit_report(
        app,
        headers=("MONTH", "BILLS", "BILLED", "OPEN", "COLLECTED %") + (("HELD",) if held else ()),
        rows=[
            [
                entry.month,
                str(entry.bills),
                entry.billed.format(),
                entry.open.format(),
                percent(entry.collected),
            ]
            + ([entry.held_money.format()] if held else [])
            for entry in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "open": app.read(bill_month_open.total_open).format(),
            "months": [
                {
                    "month": entry.month,
                    "bills": entry.bills,
                    "billed": entry.billed.format(),
                    "open": entry.open.format(),
                    "held_money": entry.held_money.format(),
                    "collected_basis_points": entry.collected,
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
