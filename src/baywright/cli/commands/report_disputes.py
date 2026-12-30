"""The disputes list: what is being argued about, for how long, and what it holds.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.money import sum_money
from baywright.store import disputes

DISPUTE_HEADERS = ("INVOICE", "CUSTOMER", "RAISED", "DAYS OPEN", "OPEN", "REASON")


def dispute_row(entry: disputes.DisputedInvoice) -> list[str]:
    """One dispute as a table row."""
    return [
        entry.number,
        entry.customer,
        entry.raised_on.isoformat(),
        str(entry.days_open),
        entry.open.format(),
        entry.reason,
    ]


def dispute_dict(entry: disputes.DisputedInvoice) -> dict[str, object]:
    """One dispute as a JSON-ready mapping."""
    return {
        "invoice": entry.number,
        "customer": entry.customer,
        "currency": entry.currency,
        "raised_on": entry.raised_on.isoformat(),
        "days_open": entry.days_open,
        "open": entry.open.format(),
        "reason": entry.reason,
    }


@report_group.command("disputes")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure the arguments by, YYYY-MM-DD. Default: today.",
)
@click.option("--customer", default=None, help="Only this partner's disputes.")
@click.option(
    "--older-than",
    "older_than",
    type=int,
    default=None,
    help="Only arguments this many days old, the ones somebody has stopped answering.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def disputes_command(
    app: AppContext,
    as_of: str | None,
    customer: str | None,
    older_than: int | None,
    csv_target: str | None,
) -> int:
    """What customers are disputing, how long the argument has run, and what it holds."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(disputes.disputes, as_of=day, customer=customer, older_than=older_than)
    if csv_target is not None:
        return emit_csv(
            headers=DISPUTE_HEADERS,
            rows=[dispute_row(entry) for entry in found],
            target=csv_target,
            label="disputes",
        )
    held = sum_money([entry.open for entry in found])
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "count": len(found),
                "open": held.format(),
                "disputes": [dispute_dict(entry) for entry in found],
            }
        )
        return 0
    if not found:
        emit_line(f"no customer is disputing a bill as of {day.isoformat()}")
        return 0
    emit_line(f"{len(found)} disputes holding {held.format()}, the longest open first")
    emit_line(render_table(DISPUTE_HEADERS, [dispute_row(entry) for entry in found]))
    return 0
