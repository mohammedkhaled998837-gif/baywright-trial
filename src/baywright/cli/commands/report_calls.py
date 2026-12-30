"""The call list: the promises due soon and the late bills nobody promised on.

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
from baywright.store import calls

CALL_HEADERS = ("INVOICE", "CUSTOMER", "WHY", "DAY", "DAYS", "OPEN")
NUMBERED_HEADERS = ("INVOICE", "CUSTOMER", "NUMBER", "WHY", "DAY", "DAYS", "OPEN")


def call_row(call: calls.Call, *, numbers: bool = False) -> list[str]:
    """One call as a table row, with the number to ring when it was asked for."""
    row = [
        call.invoice,
        call.customer,
        "promised" if call.kind == calls.PROMISE else "late",
        "" if call.on is None else call.on.isoformat(),
        str(call.days),
        call.open.format(),
    ]
    if numbers:
        row.insert(2, call.phone or "")
    return row


def call_dict(call: calls.Call) -> dict[str, object]:
    """One call as a JSON-ready mapping."""
    return {
        "invoice": call.invoice,
        "customer": call.customer,
        "phone": call.phone,
        "kind": call.kind,
        "on": None if call.on is None else call.on.isoformat(),
        "days": call.days,
        "open": call.open.format(),
    }


@report_group.command("calls")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to build the list for, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--within-days",
    "within_days",
    type=int,
    default=7,
    show_default=True,
    help="How far ahead a promise counts as due soon.",
)
@click.option("--customer", default=None, help="Only this partner's calls.")
@click.option(
    "--numbers",
    "numbers",
    is_flag=True,
    help="Add the number to ring each customer on.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def calls_command(
    app: AppContext,
    as_of: str | None,
    within_days: int,
    customer: str | None,
    numbers: bool,
    csv_target: str | None,
) -> int:
    """Who to ring today: promises falling due, and late bills with none."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(calls.calls, as_of=day, within_days=within_days, customer=customer)
    headers = NUMBERED_HEADERS if numbers else CALL_HEADERS
    rows = [call_row(call, numbers=numbers) for call in found]
    if csv_target is not None:
        return emit_csv(headers=headers, rows=rows, target=csv_target, label="calls")
    if app.json_output:
        emit_json({"as_of": day.isoformat(), "calls": [call_dict(call) for call in found]})
        return 0
    if not found:
        emit_line(f"nothing to ring about as of {day.isoformat()}")
        return 0
    late = sum(1 for call in found if call.kind == calls.LATE)
    emit_line(f"{len(found)} calls: {late} late with no promise, {len(found) - late} promised soon")
    ringable = sum(1 for call in found if call.ringable)
    if ringable < len(found):
        emit_line(f"{len(found) - ringable} of them have no number to ring")
    emit_line(render_table(headers, rows))
    return 0
