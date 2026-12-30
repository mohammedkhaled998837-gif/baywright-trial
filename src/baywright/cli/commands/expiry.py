"""The expiry report: what is going off, where, and how much of it.

One command, because the question is one question. It reads the ledger rather
than a separate list of dates, so a lot that was received, moved or picked today
is reported from the same numbers an operator sees everywhere else.
"""

from __future__ import annotations

import click

from baywright.cli.context import AppContext
from baywright.cli.options import LIMIT_OPTION
from baywright.cli.render import emit_json, emit_line, emit_records
from baywright.cli.render.expiry import EXPIRY_HEADERS, expiry_dict, expiry_row
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import EXIT_NEGATIVE
from baywright.quantity import Quantity
from baywright.store import expiry
from baywright.store import items as item_store
from baywright.store import locations as location_store

DEFAULT_DAYS = 30
MAX_DAYS = 3650


def _report(
    tx: Transaction,
    *,
    clock: Clock,
    days: int,
    item_sku: str | None,
    location_code: str | None,
    limit: int,
) -> list[expiry.ExpiringStock]:
    """Read the report, resolving the codes the operator typed."""
    item_id = None if item_sku is None else item_store.require_by_sku(tx, item_sku).id
    location_id = (
        None if location_code is None else location_store.require_by_code(tx, location_code).id
    )
    return expiry.expiring(
        tx,
        now=clock.now(),
        days=days,
        item_id=item_id,
        location_id=location_id,
        limit=limit,
    )


@click.group("expiry")
def expiry_group() -> None:
    """What is going off, and how much of it."""


@expiry_group.command("report")
@click.option(
    "--days",
    type=click.IntRange(0, MAX_DAYS),
    default=DEFAULT_DAYS,
    show_default=True,
    help="How far ahead to look. Zero reports only what has already expired.",
)
@click.option("--item", "item_sku", default=None, help="Only this item's stock.")
@click.option("--location", "location_code", default=None, help="Only this location.")
@LIMIT_OPTION
@click.pass_obj
def expiry_report(
    app: AppContext,
    days: int,
    item_sku: str | None,
    location_code: str | None,
    limit: int,
) -> int:
    """List the stock that expires inside the window, soonest first."""
    rows = app.read(
        _report,
        clock=app.clock,
        days=days,
        item_sku=item_sku,
        location_code=location_code,
        limit=limit,
    )
    total = expiry.total_of(rows)
    expired = expiry.expired_count(rows)
    if app.json_output:
        emit_json(
            {
                "days": days,
                "lots": [expiry_dict(entry) for entry in rows],
                "count": len(rows),
                "expired": expired,
                "quantity": total.format(),
            }
        )
        return 0 if rows else EXIT_NEGATIVE
    emit_records(
        app,
        rows,
        key="lots",
        headers=EXPIRY_HEADERS,
        row=expiry_row,
        as_dict=expiry_dict,
        empty=f"nothing expires within {days} days",
    )
    if rows:
        emit_line(
            f"{len(rows)} lots, {Quantity(total.milli).format()} units, {expired} already expired"
        )
    return 0 if rows else EXIT_NEGATIVE
