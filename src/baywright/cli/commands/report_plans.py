"""The instalment plans page: which plans are running, and which have slipped."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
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
@CSV_OPTION
@click.pass_obj
def plans_command(app: AppContext, as_of: str | None, at_risk: bool, csv_target: str | None) -> int:
    """The instalment plans running, the ones that have slipped first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(plans.progress, as_of=day)
    if at_risk:
        found = [entry for entry in found if entry.at_risk]

    def closing() -> str:
        slipped = sum(1 for entry in found if entry.at_risk)
        outstanding = sum_money([entry.outstanding for entry in found])
        return f"{len(found)} plans, {slipped} slipped, {outstanding.format()} still on the book"

    return emit_report(
        app,
        headers=PLAN_HEADERS,
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="plans",
        document=lambda: (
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
        ),
        empty=f"no customer is paying a bill in parts as of {day.isoformat()}",
        closing=closing,
    )
