"""The unpaid-by-month page: what part of each month's billing is still unpaid."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import bill_unpaid_month


@report_group.command("bill-unpaid-month")
@CSV_OPTION
@click.pass_obj
def bill_unpaid_month_command(app: AppContext, csv_target: str | None) -> int:
    """What part of each month's billing is still unpaid."""
    found = app.read(bill_unpaid_month.by_month)

    held = any(r.held_money.cents for r in found)

    def closing() -> str:
        worst = min(found, key=lambda month: (-month.share_basis_points, month.month))
        return f"{len(found)} months, {worst.month} is {percent(worst.share_basis_points)}% unpaid"

    return emit_report(
        app,
        headers=("MONTH", "BILLED", "PAID", "UNPAID", "SHARE %") + (("HELD",) if held else ()),
        rows=[
            [
                month.month,
                month.billed.format(),
                month.paid.format(),
                month.unpaid.format(),
                percent(month.share_basis_points),
            ]
            + ([month.held_money.format()] if held else [])
            for month in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": month.month,
                    "billed": month.billed.format(),
                    "paid": month.paid.format(),
                    "unpaid": month.unpaid.format(),
                    "held_money": month.held_money.format(),
                    "share_basis_points": month.share_basis_points,
                }
                for month in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
