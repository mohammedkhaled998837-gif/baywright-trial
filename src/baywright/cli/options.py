"""Command-line options that more than one command offers.

A listing command always pages the same way: a positive limit with a default an
operator does not have to think about. Declaring it once keeps the bound and the
default identical across the tool, and keeps a help page honest.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

import click

Command = TypeVar("Command", bound=Callable[..., int])


def csv_option(noun: str = "rows") -> Callable[[Command], Command]:
    return click.option(
        "--csv",
        "csv_target",
        default=None,
        help=f"Write the {noun} as CSV to this file, or to stdout with -.",
    )


CSV_OPTION = csv_option()


def report_limit(help_text: str) -> Callable[[Command], Command]:
    """Leave an omitted report limit to the store."""
    return click.option("--limit", type=click.IntRange(1, 500), default=None, help=help_text)


ORDER_LIMIT = report_limit("How many orders to read.")
LOT_LIMIT = report_limit("How many lots to read.")
RECEIPT_LIMIT = report_limit("How many receipts to read.")
RECEIPT_SCAN_LIMIT = report_limit("How many receipts to look through.")
RECEIPT_CHECK_LIMIT = report_limit("How many receipts to check.")
AUDIT_LIMIT = report_limit("How many audit rows to read back.")
STOCK_LIMIT = report_limit("How many stock rows to read.")
CORRECTION_LIMIT = report_limit("How many corrections to read back.")
COUNT_LIMIT = report_limit("How many counts to read.")
ORDER_SCAN_LIMIT = report_limit("How many orders to look through.")

LIMIT_OPTION = click.option("--limit", type=click.IntRange(1, 500), default=100, show_default=True)

ITEM_OPTION = click.option("--item", "item_sku", required=True, help="Item SKU.")

QUANTITY_OPTION = click.option("--quantity", required=True, help="Quantity, for example 12 or 2.5.")

LOT_OPTION = click.option(
    "--lot", "lot_code", default=None, help="Lot code, when the stock carries one."
)

RATE_CURRENCY = click.option(
    "--currency", default=None, help="Three-letter currency. Default: configured one."
)
RATE_FROM = click.option(
    "--from", "effective_from", required=True, help="Day the rate starts, YYYY-MM-DD."
)
PERIOD_START = click.option(
    "--from", "period_start", required=True, help="First day billed, YYYY-MM-DD."
)
PERIOD_END = click.option(
    "--to", "period_end", required=True, help="Day the period ends, YYYY-MM-DD."
)
SEPARATE_ENTRY = click.option(
    "--separate",
    is_flag=True,
    help="Confirm a second entry with the same bill, day, amount and reason.",
)
