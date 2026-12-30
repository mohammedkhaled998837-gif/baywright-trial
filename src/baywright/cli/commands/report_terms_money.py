"""The terms-money page: what each customer's payment terms are worth in money still owed.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import terms_money

TERMS_HEADERS = ("CUSTOMER", "NAME", "TERMS", "INVOICES", "OPEN")


def _terms(days: int | None) -> str:
    """How the term reads: a number of days, or that nobody wrote one down."""
    return "none recorded" if days is None else f"{days} days"


@report_group.command("terms-money")
@click.option(
    "--longer-than",
    "longer_than",
    type=click.IntRange(0, 365),
    default=30,
    show_default=True,
    help="The terms, in days, the share of open money is measured above.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def terms_money_command(app: AppContext, longer_than: int, csv_target: str | None) -> int:
    """Each customer's terms against what they still owe."""
    found = app.read(terms_money.by_customer)
    rows = [
        [entry.customer, entry.name, _terms(entry.days), str(entry.invoices), entry.open.format()]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=TERMS_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "longer_than": longer_than,
                "share_basis_points": app.read(terms_money.share_above, days=longer_than),
                "customers": [
                    {
                        "customer": entry.customer,
                        "name": entry.name,
                        "terms_days": entry.days,
                        "invoices": entry.invoices,
                        "open": entry.open.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no customer owes anything")
        return 0
    emit_line(render_table(TERMS_HEADERS, rows))
    owed = sum(entry.open.cents for entry in found)
    share = app.read(terms_money.share_above, days=longer_than)
    emit_line(
        f"{len(found)} customers owe {_money(owed)}, {share / 100:.1f}% of it on more than "
        f"{longer_than} days"
    )
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
