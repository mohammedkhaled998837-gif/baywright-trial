"""The unannounced-receipts page: draft receipts with no expected date."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import receipts_no_expected


@report_group.command("receipts-no-expected")
@CSV_OPTION
@click.pass_obj
def receipts_no_expected_command(app: AppContext, csv_target: str | None) -> int:
    """Draft receipts with no expected date, so nothing plans the dock for them."""
    found = app.read(receipts_no_expected.receipts_without_a_date)
    return emit_report(
        app,
        headers=("RECEIPT", "SUPPLIER", "WRITTEN AT"),
        rows=[[row.number, row.supplier, row.created_at] for row in found],
        target=csv_target,
        label="receipts",
        document=lambda: {
            "count": len(found),
            "receipts": [
                {"number": row.number, "supplier": row.supplier, "created_at": row.created_at}
                for row in found
            ],
        },
        empty="every draft receipt has an expected date",
        closing=lambda: f"{len(found)} draft receipts have no expected date",
    )
