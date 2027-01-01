"""One customer's account, read as a ledger.

A statement is the page a customer is sent and the page an operator answers the phone
with: every bill, then every payment, credit and write-off, in the order they happened,
with one running balance that is the customer's rather than any single invoice's. It is
read-only - it stores nothing - and every figure comes from the tables the balance is
computed from, so the number at the bottom is the number the reports agree with.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.cli.render.statement import STATEMENT_HEADERS, entry_dict, entry_row
from baywright.store import ledger


@click.command("statement")
@click.argument("customer")
@click.option("--from", "since", default=None, help="First day to show, YYYY-MM-DD.")
@click.option("--to", "until", default=None, help="Day after the last to show, YYYY-MM-DD.")
@CSV_OPTION
@click.pass_obj
def statement_command(
    app: AppContext,
    customer: str,
    since: str | None,
    until: str | None,
    csv_target: str | None,
) -> int:
    """Show one customer's account: every invoice and every movement, in order."""
    database = app.require_database()
    statement = ledger.customer_statement(
        database.read(),
        customer=customer,
        since=None if since is None else day_from_text(since, field="from"),
        until=None if until is None else day_from_text(until, field="to"),
    )
    if csv_target is not None:
        return emit_csv(
            headers=STATEMENT_HEADERS,
            rows=[entry_row(entry) for entry in statement.entries],
            target=csv_target,
            label="statement lines",
        )
    if app.json_output:
        emit_json(
            {
                "customer": statement.customer,
                "currency": statement.currency,
                "invoiced": statement.invoiced.format(),
                "opening": statement.opening.format(),
                "closing": statement.closing.format(),
                "outstanding": statement.outstanding.format(),
                "held_money": statement.held_money.format(),
                "entries": [entry_dict(entry, statement.currency) for entry in statement.entries],
                "count": len(statement.entries),
            }
        )
        return 0
    if statement.held_money.cents:
        emit_line(f"held money {statement.held_money.format()}")
    if not statement.entries:
        if statement.opening.cents:
            # Nothing moved inside the window, but the account was not empty when it
            # started: saying "nothing" here would hide a balance the customer still owes.
            emit_line(
                f"{statement.customer}: {statement.opening.format()} {statement.currency} "
                "brought forward, nothing moved in this window"
            )
        else:
            emit_line(f"{statement.customer} has nothing on the account in this window")
        return 0
    rows = [entry_row(entry) for entry in statement.entries]
    emit_line(render_table(STATEMENT_HEADERS, rows))
    emit_line(
        f"{statement.customer}: {statement.invoiced.format()} invoiced, "
        f"{statement.opening.format()} brought forward, "
        f"{statement.closing.format()} carried forward, "
        f"{statement.outstanding.format()} {statement.currency} still open"
    )
    return 0
