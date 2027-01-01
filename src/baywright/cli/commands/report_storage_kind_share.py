"""The storage-kind page: how the storage money divides between kinds of place."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import storage_kind_share


@report_group.command("storage-kind")
@CSV_OPTION
@click.pass_obj
def storage_kind_command(app: AppContext, csv_target: str | None) -> int:
    """How the storage money divides between the kinds of place it is stored in."""
    found = app.read(storage_kind_share.by_kind)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} kinds, most of the rent is {top.kind} at {percent(top_share)}%"

    return emit_report(
        app,
        headers=("KIND", "CHARGES", "CHARGED", "SHARE %"),
        rows=[
            [row.kind, str(row.charges), row.amount.format(), percent(share)]
            for row, share in found
        ],
        target=csv_target,
        label="kinds",
        document=lambda: {
            "count": len(found),
            "kinds": [
                {
                    "kind": row.kind,
                    "charges": row.charges,
                    "charged": row.amount.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no storage charge has been priced yet",
        closing=closing,
    )
