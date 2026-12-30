"""
Setting or clearing the number a partner is rung on, under the partner group.

Its own module because the partner commands already fill a page; the group object is
imported from there so the command sits under ``bay partner`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.partners import partner_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import partner_phone, partners


@partner_group.command("phone")
@click.argument("code")
@click.option("--phone", "phone", default=None, help="New number, or omit with --clear.")
@click.option("--clear", "clear", is_flag=True, help="Remove the number: nobody can ring them.")
@click.pass_obj
def partner_phone_command(app: AppContext, code: str, phone: str | None, clear: bool) -> int:
    """Record the number a partner is rung on, or clear it when there is none."""
    if phone is not None and clear:
        raise click.UsageError("give --phone or --clear, not both")
    if phone is None and not clear:
        current = app.read(lambda tx: partners.require_by_code(tx, code))
        if app.json_output:
            emit_json({"code": current.code, "phone": current.phone or ""})
        elif current.phone:
            emit_line(f"{current.code} is rung on {current.phone}")
        else:
            emit_line(f"{current.code} has no telephone number")
        return 0
    partner_id = app.read(lambda tx: partners.require_by_code(tx, code).id)
    changed = app.write(
        partner_phone.set_phone,
        partner_id=partner_id,
        phone=None if clear else phone,
    )
    if app.json_output:
        emit_json({"code": changed.code, "phone": changed.after})
        return 0
    if not changed.after:
        emit_line(f"{changed.code} has no telephone number now")
        return 0
    emit_line(f"{changed.code} is rung on {changed.after}")
    return 0
