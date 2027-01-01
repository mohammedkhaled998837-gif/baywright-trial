"""The bills-at-a-rate page: the live bills charged at one tax rate."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.errors import InputError
from baywright.store import tax_rate_bills

BASIS_POINTS: int = 100


def _rate(percent: str) -> Decimal:
    """The rate as a number, refusing anything that is not a percentage."""
    try:
        rate = Decimal(percent)
    except InvalidOperation:
        raise InputError("tax percent has to be a number", field="percent", value=percent) from None
    if not rate.is_finite() or not 0 <= rate <= 100:
        raise InputError("tax percent has to be between 0 and 100", field="percent", value=percent)
    return rate


@report_group.command("tax-rate-bills")
@click.option("--percent", default="14", help="The tax rate to list, as a percent.")
@CSV_OPTION
@click.pass_obj
def tax_rate_bills_command(app: AppContext, percent: str, csv_target: str | None) -> int:
    """The live bills charged at one tax rate, with the money they carried."""
    rate = _rate(percent)
    points = int((rate * BASIS_POINTS).to_integral_value(rounding=ROUND_HALF_UP))
    found = app.read(lambda tx: tax_rate_bills.at_rate(tx, basis_points=points))

    def closing() -> str:
        tax = app.read(lambda tx: tax_rate_bills.tax_at_rate(tx, basis_points=points))
        return f"{len(found)} bills at {Decimal(points) / BASIS_POINTS:.2f}%, {tax.format()} of tax"

    return emit_report(
        app,
        headers=("CUSTOMER", "BILL", "PERIOD", "SUBTOTAL", "TAX"),
        rows=[
            [bill.customer, bill.number, bill.period, bill.subtotal.format(), bill.tax.format()]
            for bill in found
        ],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "basis_points": points,
            "bills": [
                {
                    "customer": bill.customer,
                    "number": bill.number,
                    "period": bill.period,
                    "subtotal": bill.subtotal.format(),
                    "tax": bill.tax.format(),
                }
                for bill in found
            ],
        },
        empty=f"no live bill has been charged at {Decimal(points) / BASIS_POINTS:.2f}%",
        closing=closing,
    )
