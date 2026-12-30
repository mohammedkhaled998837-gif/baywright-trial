"""Command-line options that more than one command offers.

A listing command always pages the same way: a positive limit with a default an
operator does not have to think about. Declaring it once keeps the bound and the
default identical across the tool, and keeps a help page honest.
"""

from __future__ import annotations

import click

LIMIT_OPTION = click.option("--limit", type=click.IntRange(1, 500), default=100, show_default=True)

ITEM_OPTION = click.option("--item", "item_sku", required=True, help="Item SKU.")

QUANTITY_OPTION = click.option("--quantity", required=True, help="Quantity, for example 12 or 2.5.")

LOT_OPTION = click.option(
    "--lot", "lot_code", default=None, help="Lot code, when the stock carries one."
)
