"""Every payment and credit against one bill, under the invoice group.

Its own module because the invoice commands already fills a page; the group object is
imported from there so the command sits under ``bay invoice`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.invoice import invoice_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import invoice_trace

TRACE_HEADERS = ("AT", "KIND", "AMOUNT", "REFERENCE")


@invoice_group.command("trace")
@click.argument("number")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def invoice_trace_command(app: AppContext, number: str, csv_target: str | None) -> int:
    """Every payment and credit against one bill, with the balance left."""
    traced = app.read(invoice_trace.trace, number=number)
    rows = [
        [entry.at, entry.kind, entry.amount.format(), entry.reference] for entry in traced.entries
    ]
    if csv_target is not None:
        return emit_csv(headers=TRACE_HEADERS, rows=rows, target=csv_target, label="entries")
    if app.json_output:
        emit_json(
            {
                "number": traced.number,
                "total": traced.total.format(),
                "balance": traced.balance.format(),
                "entries": [
                    {
                        "at": entry.at,
                        "kind": entry.kind,
                        "amount": entry.amount.format(),
                        "reference": entry.reference,
                    }
                    for entry in traced.entries
                ],
            }
        )
        return 0
    if not rows:
        emit_line(f"bill {traced.number} has nothing paid or credited against it")
        emit_line(f"balance {traced.balance.format()}")
        return 0
    emit_line(render_table(TRACE_HEADERS, rows))
    emit_line(f"balance {traced.balance.format()}")
    return 0
