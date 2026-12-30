"""The instalment plans page: which plans are running, and which have slipped.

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
from baywright.store import plans

PLAN_HEADERS = ("INVOICE", "CUSTOMER", "PARTS", "PAID", "MISSED", "TO COME", "NEXT", "OUTSTANDING")


def _row(entry: plans.PlanProgress) -> list[str]:
    """One plan as a row of the page."""
    return [
        entry.invoice,
        entry.customer,
        str(entry.parts),
        str(entry.kept),
        str(entry.missed),
        str(entry.upcoming),
        "" if entry.next_on is None else entry.next_on.isoformat(),
        entry.outstanding.format(),
    ]


@report_group.command("plans")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the plans by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--at-risk",
    "at_risk",
    is_flag=True,
    help="Only the plans where a part has been missed and the bill still owes money.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def plans_command(app: AppContext, as_of: str | None, at_risk: bool, csv_target: str | None) -> int:
    """The instalment plans running, the ones that have slipped first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(plans.progress, as_of=day)
    if at_risk:
        found = [entry for entry in found if entry.at_risk]
    if csv_target is not None:
        return emit_csv(
            headers=PLAN_HEADERS,
            rows=[_row(entry) for entry in found],
            target=csv_target,
            label="plans",
        )
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "count": len(found),
                "at_risk": sum(1 for entry in found if entry.at_risk),
                "outstanding": sum_money([entry.outstanding for entry in found]).format(),
                "plans": [
                    {
                        "invoice": entry.invoice,
                        "customer": entry.customer,
                        "parts": entry.parts,
                        "paid": entry.kept,
                        "missed": entry.missed,
                        "to_come": entry.upcoming,
                        "next_on": None if entry.next_on is None else entry.next_on.isoformat(),
                        "outstanding": entry.outstanding.format(),
                        "at_risk": entry.at_risk,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line(f"no customer is paying a bill in parts as of {day.isoformat()}")
        return 0
    emit_line(render_table(PLAN_HEADERS, [_row(entry) for entry in found]))
    slipped = sum(1 for entry in found if entry.at_risk)
    outstanding = sum_money([entry.outstanding for entry in found])
    emit_line(f"{len(found)} plans, {slipped} slipped, {outstanding.format()} still on the book")
    return 0
