"""The credit-mix page: what the credit notes were for, and which reason costs the most."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
from baywright.store import credit_mix


@report_group.command("credit-mix")
@CSV_OPTION
@click.pass_obj
def credit_mix_command(app: AppContext, csv_target: str | None) -> int:
    """What the credit notes were given for, the most expensive reason first."""
    found = app.read(credit_mix.by_reason)

    def closing() -> str:
        total = sum(entry.amount.cents for entry in found)
        basis = app.read(credit_mix.share)
        share = f"{basis / 100:.1f}%"
        return (
            f"{len(found)} reasons, {format_cents(total)} credited back "
            f"({share} of what was billed)"
        )

    return emit_report(
        app,
        headers=("REASON", "NOTES", "AMOUNT", "EACH"),
        rows=[
            [entry.reason, str(entry.notes), entry.amount.format(), entry.average.format()]
            for entry in found
        ],
        target=csv_target,
        label="reasons",
        document=lambda: {
            "count": len(found),
            "billed": app.read(credit_mix.billed).format(),
            "credited": format_cents(sum(entry.amount.cents for entry in found)),
            "share_basis_points": app.read(credit_mix.share),
            "reasons": [
                {
                    "reason": entry.reason,
                    "notes": entry.notes,
                    "amount": entry.amount.format(),
                    "each": entry.average.format(),
                }
                for entry in found
            ],
        },
        empty="no credit note has been given",
        closing=closing,
    )
