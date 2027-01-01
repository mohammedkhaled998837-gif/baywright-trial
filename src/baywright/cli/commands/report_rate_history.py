"""The rate-history page: every rate set, and whether anything was priced at it."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import rate_history


def _cents(cents: int) -> str:
    """Render a per-unit rate as money with two decimals."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"


@report_group.command("rate-history")
@click.option(
    "--unused",
    "unused_only",
    is_flag=True,
    help="Only the rates no charge was ever priced at.",
)
@CSV_OPTION
@click.pass_obj
def rate_history_command(app: AppContext, unused_only: bool, csv_target: str | None) -> int:
    """Every rate the warehouse set, with how many charges used it."""
    found = app.read(rate_history.unused if unused_only else rate_history.rates)

    def closing() -> str:
        quiet = sum(1 for entry in found if not entry.used)
        return f"{len(found)} rates, {quiet} of them never priced anything"

    return emit_report(
        app,
        headers=("KIND", "RATE FOR", "RATE", "FROM", "CHARGES"),
        rows=[
            [
                entry.kind,
                entry.rate_kind,
                _cents(entry.cents),
                entry.effective_from.isoformat(),
                str(entry.charges),
            ]
            for entry in found
        ],
        target=csv_target,
        label="rates",
        document=lambda: {
            "count": len(found),
            "rates": [
                {
                    "kind": entry.kind,
                    "rate_for": entry.rate_kind,
                    "rate": _cents(entry.cents),
                    "from": entry.effective_from.isoformat(),
                    "charges": entry.charges,
                }
                for entry in found
            ],
        },
        empty="no rate has been set yet",
        closing=closing,
    )
