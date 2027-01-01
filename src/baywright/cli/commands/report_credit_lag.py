"""The credit-lag page: how long after a bill went out it had to be corrected."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import bill_delays, customer_delays
from baywright.store import credit_lag

CREDIT_HEADERS = ("INVOICE", "CUSTOMER", "ISSUED", "CREDITED", "DAYS", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "CREDITS", "AVERAGE DAYS", "WORST DAYS", "CREDITED")


@report_group.command("credit-lag")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per credit note.",
)
@CSV_OPTION
@click.pass_obj
def credit_lag_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """How many days passed between a bill and the credit note that corrected it."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(credit_lag.corrections)

    def closing() -> str:
        slowest = found[0]
        return f"{len(found)} corrections, the slowest was {slowest.invoice} at {slowest.days} days"

    return bill_delays(
        app,
        [(r.invoice, r.customer, r.issued_on, r.credited_on, r.days, r.amount) for r in found],
        csv_target,
        headers=CREDIT_HEADERS,
        label="credits",
        fields=("credits", "credited"),
        empty="no bill has been corrected yet",
        closing=closing,
    )


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same corrections per customer, the slowest average first."""
    found = app.read(credit_lag.by_customer)

    def closing() -> str:
        slowest = found[0]
        return (
            f"{len(found)} customers corrected, "
            f"the slowest {slowest.customer} at {slowest.days} days"
        )

    return customer_delays(
        app,
        [(r.customer, r.credits, r.days, r.worst_days, r.amount) for r in found],
        csv_target,
        headers=CUSTOMER_HEADERS,
        fields=("credits", "credited"),
        empty="no bill has been corrected yet",
        closing=closing,
    )
