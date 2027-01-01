"""
The chase list: who to ring about stock still waiting for a shelf.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, RECEIPT_SCAN_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import chase_list


@report_group.command("chase-list")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure the wait against, YYYY-MM-DD. Default: today.",
)
@RECEIPT_SCAN_LIMIT
@CSV_OPTION
@click.pass_obj
def chase_list_command(
    app: AppContext, as_of: str | None, limit: int | None, csv_target: str | None
) -> int:
    """The receipts with stock waiting, and the supplier to ring about each."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(chase_list.chase_list, as_of=day, limit=limit)
    return emit_report(
        app,
        headers=("RECEIPT", "SUPPLIER", "NUMBER", "AGE", "OUTSTANDING"),
        rows=[
            [
                chase.number,
                chase.supplier,
                chase.phone or "",
                str(chase.age_days),
                chase.outstanding.format(),
            ]
            for chase in found.chases
        ],
        target=csv_target,
        label="receipts",
        document=lambda: {
            "as_of": day.isoformat(),
            "receipts": found.receipts,
            "ringable": found.ringable,
            "outstanding": found.outstanding.format(),
            "chases": [
                {
                    "number": chase.number,
                    "supplier": chase.supplier,
                    "phone": chase.phone,
                    "age_days": chase.age_days,
                    "outstanding": chase.outstanding.format(),
                }
                for chase in found.chases
            ],
        },
        empty="nothing is waiting for a shelf, so nothing to chase",
        closing=lambda: (
            f"{len(found.chases)} receipts to chase, {found.outstanding.format()} waiting, "
            f"{found.ringable} with a number to ring"
        ),
    )
