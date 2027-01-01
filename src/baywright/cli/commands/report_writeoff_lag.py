"""The write-off-lag page: how long a bill was chased before it was given up."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import bill_delays, customer_delays
from baywright.store import writeoff_lag

WRITE_OFF_HEADERS = ("INVOICE", "CUSTOMER", "ISSUED", "GIVEN UP", "DAYS", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "WRITE-OFFS", "AVERAGE DAYS", "WORST DAYS", "AMOUNT")


@report_group.command("writeoff-lag")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per write-off.",
)
@CSV_OPTION
@click.pass_obj
def writeoff_lag_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """How many days passed between a bill and the warehouse giving up on it."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(writeoff_lag.write_offs)

    def closing() -> str:
        longest = found[0]
        return (
            f"{len(found)} write-offs, "
            f"the longest chase was {longest.invoice} at {longest.days} days"
        )

    return bill_delays(
        app,
        [(r.invoice, r.customer, r.issued_on, r.given_up_on, r.days, r.amount) for r in found],
        csv_target,
        headers=WRITE_OFF_HEADERS,
        label="write-offs",
        fields=("write_offs", "given_up"),
        empty="no bill has been written off yet",
        closing=closing,
    )


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same write-offs per customer, the longest average first."""
    found = app.read(writeoff_lag.by_customer)

    def closing() -> str:
        longest = found[0]
        return (
            f"{len(found)} customers written off, "
            f"the longest {longest.customer} at {longest.days} days"
        )

    return customer_delays(
        app,
        [(r.customer, r.write_offs, r.days, r.worst_days, r.amount) for r in found],
        csv_target,
        headers=CUSTOMER_HEADERS,
        fields=("write_offs", "amount"),
        empty="no bill has been written off yet",
        closing=closing,
    )
