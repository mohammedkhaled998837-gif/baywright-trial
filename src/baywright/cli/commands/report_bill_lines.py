"""The bill-lines page: the single charges that carry the money on a bill."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import bill_lines


def _cells(line: bill_lines.BigLine) -> list[str]:
    """One rendered row."""
    return [
        line.invoice,
        line.customer,
        line.kind,
        line.amount.format(),
        line.subtotal.format(),
        percent(line.share),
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
@CSV_OPTION
@click.pass_obj
def bill_lines_command(
    app: AppContext, limit: int, dominating: bool, csv_target: str | None
) -> int:
    """The largest single charges on the live bills, and the part of each bill they are."""
    if dominating:
        found = app.read(bill_lines.dominated)
    else:
        found = app.read(bill_lines.largest, limit=limit)

    def closing() -> str:
        biggest = found[0]
        return (
            f"{len(found)} lines, the largest is {biggest.amount.format()} on "
            f"{biggest.invoice} ({percent(biggest.share)}% of it)"
        )

    return emit_report(
        app,
        headers=("INVOICE", "CUSTOMER", "KIND", "AMOUNT", "BILL TOTAL", "SHARE %"),
        rows=[_cells(line) for line in found],
        target=csv_target,
        label="lines",
        document=lambda: {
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
        },
        empty="no bill carries a line yet",
        closing=closing,
    )
