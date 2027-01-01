"""The supplier-share page: what part of the receipts each supplier sends."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import receipt_supplier_share


@report_group.command("receipt-supplier-share")
@CSV_OPTION
@click.pass_obj
def receipt_supplier_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the receipts each supplier sends, and how many of them were posted."""
    found = app.read(receipt_supplier_share.by_supplier)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} suppliers, {top.supplier} is {percent(top_share)}% of the trucks"

    return emit_report(
        app,
        headers=("SUPPLIER", "RECEIPTS", "POSTED", "SHARE %"),
        rows=[
            [row.supplier, str(row.receipts), str(row.posted), percent(share)]
            for row, share in found
        ],
        target=csv_target,
        label="suppliers",
        document=lambda: {
            "count": len(found),
            "suppliers": [
                {
                    "supplier": row.supplier,
                    "receipts": row.receipts,
                    "posted": row.posted,
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no receipt has been created yet",
        closing=closing,
    )
