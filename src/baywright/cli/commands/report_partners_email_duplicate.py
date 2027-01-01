"""The shared-address page: one inbox answering for two partners."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import partners_email_duplicate


@report_group.command("partners-email-duplicate")
@CSV_OPTION
@click.pass_obj
def partners_email_duplicate_command(app: AppContext, csv_target: str | None) -> int:
    """Addresses two or more partners answer at, which is one inbox for two accounts."""
    found = app.read(partners_email_duplicate.shared_addresses)
    return emit_report(
        app,
        headers=("ADDRESS", "CODES"),
        rows=[[row.address, ", ".join(row.codes)] for row in found],
        target=csv_target,
        label="addresses",
        document=lambda: {
            "count": len(found),
            "addresses": [{"address": row.address, "codes": list(row.codes)} for row in found],
        },
        empty="every partner has its own email address",
        closing=lambda: f"{len(found)} addresses are shared by more than one partner",
    )
