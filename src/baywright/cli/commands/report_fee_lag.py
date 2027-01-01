"""The fee-lag page: how long after a bill the extra charge was discovered."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import bill_delays, customer_delays
from baywright.store import fee_lag

FEE_HEADERS = ("INVOICE", "CUSTOMER", "ISSUED", "CHARGED", "DAYS", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "FEES", "AVERAGE DAYS", "WORST DAYS", "CHARGED")


@report_group.command("fee-lag")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per fee.",
)
@CSV_OPTION
@click.pass_obj
def fee_lag_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """How many days passed between a bill and the extra charge it turned out to need."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(fee_lag.charges)

    def closing() -> str:
        latest = found[0]
        return f"{len(found)} fees, the latest found was {latest.invoice} at {latest.days} days"

    return bill_delays(
        app,
        [(r.invoice, r.customer, r.issued_on, r.charged_on, r.days, r.amount) for r in found],
        csv_target,
        headers=FEE_HEADERS,
        label="fees",
        fields=("fees", "charged"),
        empty="no fee has been added after issue",
        closing=closing,
    )


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same fees per customer, the latest average first."""
    found = app.read(fee_lag.by_customer)

    def closing() -> str:
        latest = found[0]
        return (
            f"{len(found)} customers charged late, "
            f"the latest {latest.customer} at {latest.days} days"
        )

    return customer_delays(
        app,
        [(r.customer, r.fees, r.days, r.worst_days, r.amount) for r in found],
        csv_target,
        headers=CUSTOMER_HEADERS,
        fields=("fees", "charged"),
        empty="no fee has been added after issue",
        closing=closing,
    )
