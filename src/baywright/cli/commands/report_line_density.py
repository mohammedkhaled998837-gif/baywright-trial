"""The line-density page: how much detail a bill carries."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import line_density


@report_group.command("line-density")
@CSV_OPTION
@click.pass_obj
def line_density_command(app: AppContext, csv_target: str | None) -> int:
    """How many lines sit behind each customer's bills, and what a line is worth."""
    found = app.read(line_density.by_customer)

    def closing() -> str:
        densest = found[0]
        return (
            f"{len(found)} customers, the most lines is {densest.customer} at {densest.lines} "
            f"({densest.per_line.format()} each)"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "BILLS", "LINES", "CHARGED", "PER LINE"),
        rows=[
            [
                entry.customer,
                str(entry.bills),
                str(entry.lines),
                entry.charged.format(),
                entry.per_line.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": entry.customer,
                    "bills": entry.bills,
                    "lines": entry.lines,
                    "charged": entry.charged.format(),
                    "per_line": entry.per_line.format(),
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
