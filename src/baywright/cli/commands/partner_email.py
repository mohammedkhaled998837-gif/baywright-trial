"""Correcting where a partner is written, under the partner group.

Its own module because the partner commands already fill a page; the group object is imported
from there so the command sits under ``bay partner`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.partners import partner_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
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
    if email is not None and clear:
        raise click.UsageError("give --email or --clear, not both")
    if email is None and not clear:
        current = app.read(lambda tx: partners.require_by_code(tx, code))
        if app.json_output:
            emit_json({"code": current.code, "email": current.email or ""})
        elif current.email:
            emit_line(f"{current.code} is written to {current.email}")
        else:
            emit_line(f"{current.code} has no email address")
        return 0
    partner_id = app.read(lambda tx: partners.require_by_code(tx, code).id)
    changed = app.write(
        partner_email.set_email,
        partner_id=partner_id,
        email=None if clear else email,
    )
    if app.json_output:
        emit_json({"code": changed.code, "email": changed.after})
        return 0
    if not changed.after:
        emit_line(f"{changed.code} has no email address now")
        return 0
    emit_line(f"{changed.code} is written to {changed.after}")
    return 0
