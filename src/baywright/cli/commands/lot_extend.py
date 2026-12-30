"""Correcting one lot's expiry date, under the lot group.

Its own module because :mod:`baywright.cli.commands.lots` already fills a page; the group object is
imported from there so the command sits under ``bay lot`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import expiry_from_date, lot_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import lots


@lot_group.command("extend")
@click.argument("reference")
@click.option("--expires", "expires_text", required=True, help="Corrected expiry date, YYYY-MM-DD.")
@click.pass_obj
def lot_extend_command(app: AppContext, reference: str, expires_text: str) -> int:
    """Record a corrected expiry date on one lot, keeping the old one on the audit trail."""
    moment = expiry_from_date(expires_text)
    lot_id = app.read(lambda tx: lots.resolve(tx, reference).id)
    updated = app.write(lots.extend_expiry, lot_id=lot_id, expires_at=moment)
    if app.json_output:
        emit_json(
            {
                "code": updated.code,
                "expires_on": updated.expires_at.date().isoformat() if updated.expires_at else "",
            }
        )
        return 0
    emit_line(f"lot {updated.code} now expires {moment.date().isoformat()}")
    return 0
