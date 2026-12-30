"""The bills-at-a-rate page: the live bills charged at one tax rate.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.errors import InputError
from baywright.store import tax_rate_bills

BILL_HEADERS = ("CUSTOMER", "BILL", "PERIOD", "SUBTOTAL", "TAX")
BASIS_POINTS: int = 100


def _rate(percent: str) -> float:
    """The rate as a number, refusing anything that is not a percentage."""
    try:
        rate = float(percent)
    except ValueError:
        raise InputError("tax percent has to be a number", field="percent", value=percent) from None
    if not 0 <= rate <= 100:
        raise InputError("tax percent has to be between 0 and 100", field="percent", value=percent)
    return rate


@report_group.command("tax-rate-bills")
@click.option("--percent", default="14", help="The tax rate to list, as a percent.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def tax_rate_bills_command(app: AppContext, percent: str, csv_target: str | None) -> int:
    """The live bills charged at one tax rate, with the money they carried."""
    rate = _rate(percent)
    points = round(rate * BASIS_POINTS)
    found = app.read(lambda tx: tax_rate_bills.at_rate(tx, basis_points=points))
    rows = [
        [bill.customer, bill.number, bill.period, bill.subtotal.format(), bill.tax.format()]
        for bill in found
    ]
    if csv_target is not None:
        return emit_csv(headers=BILL_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line(f"no live bill has been charged at {rate:.2f}%")
        return 0
    emit_line(render_table(BILL_HEADERS, rows))
    tax = app.read(lambda tx: tax_rate_bills.tax_at_rate(tx, basis_points=points))
    emit_line(f"{len(found)} bills at {rate:.2f}%, {tax.format()} of tax")
    return 0
