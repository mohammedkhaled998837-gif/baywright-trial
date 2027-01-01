"""The fee-mix page: what the charges added after issue were for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
from baywright.store import fee_mix


@report_group.command("fee-mix")
@CSV_OPTION
@click.pass_obj
def fee_mix_command(app: AppContext, csv_target: str | None) -> int:
    """What the fees added after issue were for, the most valuable reason first."""
    found = app.read(fee_mix.by_reason)

    def closing() -> str:
        total = sum(entry.amount.cents for entry in found)
        basis = app.read(fee_mix.share)
        share = f"{basis / 100:.1f}%"
        return f"{len(found)} reasons, {format_cents(total)} added ({share} of what was billed)"

    return emit_report(
        app,
        headers=("REASON", "FEES", "AMOUNT", "EACH"),
        rows=[
            [entry.reason, str(entry.fees), entry.amount.format(), entry.average.format()]
            for entry in found
        ],
        target=csv_target,
        label="reasons",
        document=lambda: {
            "count": len(found),
            "billed": app.read(fee_mix.billed).format(),
            "share_basis_points": app.read(fee_mix.share),
            "reasons": [
                {
                    "reason": entry.reason,
                    "fees": entry.fees,
                    "amount": entry.amount.format(),
                    "each": entry.average.format(),
                }
                for entry in found
            ],
        },
        empty="no fee has been added after issue",
        closing=closing,
    )
