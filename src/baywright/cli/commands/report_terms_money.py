"""The terms-money page: what each customer's payment terms are worth in money still owed."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
from baywright.store import terms_money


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
@CSV_OPTION
@click.pass_obj
def terms_money_command(app: AppContext, longer_than: int, csv_target: str | None) -> int:
    """Each customer's terms against what they still owe."""
    found = app.read(terms_money.by_customer)

    def closing() -> str:
        owed = sum(entry.open.cents for entry in found)
        share = app.read(terms_money.share_above, days=longer_than)
        return (
            f"{len(found)} customers owe {format_cents(owed)}, "
            f"{share / 100:.1f}% of it on more than "
            f"{longer_than} days"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "NAME", "TERMS", "INVOICES", "OPEN"),
        rows=[
            [
                entry.customer,
                entry.name,
                _terms(entry.days),
                str(entry.invoices),
                entry.open.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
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
        },
        empty="no customer owes anything",
        closing=closing,
    )
