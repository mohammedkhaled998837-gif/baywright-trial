"""The bad-address page: partners whose email cannot be sent to."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import partners_email_invalid


@report_group.command("partners-email-invalid")
@CSV_OPTION
@click.pass_obj
def partners_email_invalid_command(app: AppContext, csv_target: str | None) -> int:
    """Addresses that cannot be sent to, which bounce hours after the bill was posted."""
    found = app.read(partners_email_invalid.bad_addresses)
    return emit_report(
        app,
        headers=("CODE", "NAME", "ADDRESS"),
        rows=[[row.code, row.name, row.address] for row in found],
        target=csv_target,
        label="addresses",
        document=lambda: {
            "count": len(found),
            "addresses": [
                {"code": row.code, "name": row.name, "address": row.address} for row in found
            ],
        },
        empty="every partner address can be sent to",
        closing=lambda: f"{len(found)} partner addresses cannot be sent to",
    )
