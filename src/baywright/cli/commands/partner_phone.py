"""
Setting or clearing the number a partner is rung on, under the partner group.

Its own module because the partner commands already fill a page; the group object is
imported from there so the command sits under ``bay partner`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.partners import partner_group
from baywright.cli.context import AppContext
from baywright.cli.fields import change_requested, emit_field
from baywright.store import partner_phone, partners


@partner_group.command("phone")
@click.argument("code")
@click.option("--phone", "phone", default=None, help="New number, or omit with --clear.")
@click.option("--clear", "clear", is_flag=True, help="Remove the number: nobody can ring them.")
@click.pass_obj
def partner_phone_command(app: AppContext, code: str, phone: str | None, clear: bool) -> int:
    """Record the number a partner is rung on, or clear it when there is none."""
    changing = change_requested("phone", phone, clear)
    partner = app.read(lambda tx: partners.require_by_code(tx, code))
    if changing:
        changed = app.write(partner_phone.set_phone, partner_id=partner.id, phone=phone)
        code, number = changed.code, changed.after
    else:
        code, number = partner.code, partner.phone or ""
    return emit_field(
        app,
        "code",
        code,
        "phone",
        number,
        changed=changing,
        missing="telephone number",
        present=f" is rung on {number}",
    )
