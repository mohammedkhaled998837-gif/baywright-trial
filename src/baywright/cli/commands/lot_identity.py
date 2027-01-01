"""Correcting a lot's code or arrival day, under the lot group.

Its own module because the lot commands already fill a page; the group object is imported from
there so the commands sit under ``bay lot`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import lot_group, received_from_date
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import lot_identity, lots


@lot_group.command("recode")
@click.argument("reference")
@click.option("--code", "code", required=True, help="Corrected lot code.")
@click.pass_obj
def lot_recode_command(app: AppContext, reference: str, code: str) -> int:
    """Record a corrected lot code, refusing one another lot of the item carries."""
    lot_id = app.read(lambda tx: lots.resolve(tx, reference).id)
    changed = app.write(lot_identity.set_code, lot_id=lot_id, code=code)
    if app.json_output:
        emit_json({"code": changed.code})
        return 0
    emit_line(f"lot is now {changed.code}")
    return 0


@lot_group.command("received")
@click.argument("reference")
@click.option("--on", "on_text", required=True, help="Day it actually arrived, YYYY-MM-DD.")
@click.pass_obj
def lot_received_command(app: AppContext, reference: str, on_text: str) -> int:
    """Record the day a lot actually arrived, when the label said otherwise."""
    lot_id = app.read(lambda tx: lots.resolve(tx, reference).id)
    changed = app.write(
        lot_identity.set_received,
        lot_id=lot_id,
        received_at=received_from_date(app, on_text),
    )
    if app.json_output:
        emit_json(
            {
                "code": changed.code,
                "received_on": changed.after,
                "changes": [
                    {
                        "id": r.charge,
                        "amount": r.after.format(),
                        "difference": r.change.format(),
                        "invoice": r.invoice,
                    }
                    for r in changed.changes
                ],
            }
        )
        return 0
    emit_line(f"lot {changed.code} arrived {changed.after}")
    for r in changed.changes:
        emit_line(f"{r.charge} now {r.after.format()}, difference {r.change.format()}")
    return 0
