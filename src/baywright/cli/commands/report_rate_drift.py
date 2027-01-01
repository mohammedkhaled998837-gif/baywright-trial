"""The rate-drift page: which rate each month's charges were actually priced at."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import rate_drift


def _cents(cents: int) -> str:
    """Render a per-unit rate as money with two decimals."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"


@report_group.command("rate-drift")
@click.option(
    "--drift-only",
    "drift_only",
    is_flag=True,
    help="Only the months that were priced at more than one rate.",
)
@CSV_OPTION
@click.pass_obj
def rate_drift_command(app: AppContext, drift_only: bool, csv_target: str | None) -> int:
    """The lowest and highest rate each month's charges were priced at, by kind."""
    found = app.read(rate_drift.drifting if drift_only else rate_drift.months)

    def closing() -> str:
        drift = [entry for entry in found if entry.spread > 0]
        return f"{len(found)} months priced, {len(drift)} of them at more than one rate"

    return emit_report(
        app,
        headers=("MONTH", "KIND", "CHARGES", "LOWEST", "HIGHEST", "SPREAD", "CHARGED"),
        rows=[
            [
                entry.month,
                entry.kind,
                str(entry.charges),
                _cents(entry.lowest_cents),
                _cents(entry.highest_cents),
                _cents(entry.spread),
                entry.amount.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": entry.month,
                    "kind": entry.kind,
                    "charges": entry.charges,
                    "lowest": _cents(entry.lowest_cents),
                    "highest": _cents(entry.highest_cents),
                    "spread": _cents(entry.spread),
                    "charged": entry.amount.format(),
                }
                for entry in found
            ],
        },
        empty="no charge has been priced yet",
        closing=closing,
    )
