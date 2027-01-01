"""Correcting where a partner is written, under the partner group.

Its own module because the partner commands already fill a page; the group object is imported
from there so the command sits under ``bay partner`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.partners import partner_group
from baywright.cli.context import AppContext
from baywright.cli.fields import change_requested, emit_field
from baywright.store import partner_email, partners


@partner_group.command("email")
@click.argument("code")
@click.option("--email", "email", default=None, help="New address, or omit with --clear.")
@click.option(
    "--clear", "clear", is_flag=True, help="Remove the address: nobody can write to them."
)
@click.pass_obj
def partner_email_command(app: AppContext, code: str, email: str | None, clear: bool) -> int:
    """Record where a partner is written, or clear it when there is no address."""
    changing = change_requested("email", email, clear)
    partner = app.read(lambda tx: partners.require_by_code(tx, code))
    if changing:
        changed = app.write(partner_email.set_email, partner_id=partner.id, email=email)
        code, address = changed.code, changed.after
    else:
        code, address = partner.code, partner.email or ""
    return emit_field(
        app,
        "code",
        code,
        "email",
        address,
        changed=changing,
        missing="email address",
        present=f" is written to {address}",
    )
