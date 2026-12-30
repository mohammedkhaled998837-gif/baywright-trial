"""
The hold aging page: who was stopped by hand and for how long.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_hold_aging

HEADERS = ("CUSTOMER", "NAME", "HELD ON", "DAYS", "REVIEW", "REASON")


@report_group.command("credit-hold-aging")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to count the hold against, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_hold_aging_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """Customers stopped by hand, the oldest hold first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(credit_hold_aging.report, as_of=day)
    rows = [
        [
            partner.code,
            partner.name,
            "" if partner.held_on is None else partner.held_on.isoformat(),
            "" if partner.days_held is None else str(partner.days_held),
            "" if partner.review_on is None else partner.review_on.isoformat(),
            partner.reason,
        ]
        for partner in found.partners
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "customers": len(found.partners),
                "oldest": found.oldest,
                "due_review": found.due_review,
                "rows": [
                    {
                        "customer": partner.code,
                        "name": partner.name,
                        "held_on": None if partner.held_on is None else partner.held_on.isoformat(),
                        "days_held": partner.days_held,
                        "review_on": (
                            None if partner.review_on is None else partner.review_on.isoformat()
                        ),
                        "reason": partner.reason,
                    }
                    for partner in found.partners
                ],
            }
        )
        return 0
    if not found.partners:
        emit_line("no customer is on a manual credit hold")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.partners)} customers held by hand, oldest {found.oldest} days, "
        f"{found.due_review} due a review"
    )
    return 0
