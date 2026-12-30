"""The supplier-share page: what part of the receipts each supplier sends.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_supplier_share

SUPPLIER_HEADERS = ("SUPPLIER", "RECEIPTS", "POSTED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("receipt-supplier-share")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_supplier_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the receipts each supplier sends, and how many of them were posted."""
    found = app.read(receipt_supplier_share.by_supplier)
    rows = [
        [row.supplier, str(row.receipts), str(row.posted), _percent(share)] for row, share in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SUPPLIER_HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line("no receipt has been created yet")
        return 0
    emit_line(render_table(SUPPLIER_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} suppliers, {top.supplier} is {_percent(top_share)}% of the trucks")
    return 0
