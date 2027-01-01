"""The realised-rate page: what the handling money came to per unit, kind by kind."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import rate_realised


@report_group.command("realised-rate")
@CSV_OPTION
@click.pass_obj
def realised_rate_command(app: AppContext, csv_target: str | None) -> int:
    """What each kind of handling document realised per thousand units."""
    found = app.read(rate_realised.by_kind)

    def closing() -> str:
        best = found[0]
        return (
            f"{len(found)} kinds, "
            f"{best.kind} realises {best.per_thousand.format()} a thousand units"
        )

    return emit_report(
        app,
        headers=("KIND", "DOCUMENTS", "UNITS", "CHARGED", "PER 1000"),
        rows=[
            [
                entry.kind,
                str(entry.documents),
                str(entry.quantity_milli // 1000),
                entry.amount.format(),
                entry.per_thousand.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="kinds",
        document=lambda: {
            "count": len(found),
            "kinds": [
                {
                    "kind": entry.kind,
                    "documents": entry.documents,
                    "units": entry.quantity_milli // 1000,
                    "charged": entry.amount.format(),
                    "per_thousand": entry.per_thousand.format(),
                }
                for entry in found
            ],
        },
        empty="no handling charge has been priced yet",
        closing=closing,
    )
