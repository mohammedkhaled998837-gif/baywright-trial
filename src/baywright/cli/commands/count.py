"""Commands for cycle counts: open a location, record what is found, post it.

A count is opened for one location and snapshots what the ledger says is there.
The counter records a quantity per line, and posting writes one correction per
difference into the stock ledger. Nothing is edited in place: the count document
says what was expected and what was found, and the ledger says what changed.
"""

from __future__ import annotations

import click

from baywright.cli.commands.documents import show_document
from baywright.cli.context import AppContext
from baywright.cli.options import ITEM_OPTION, LIMIT_OPTION, LOT_OPTION
from baywright.cli.render import emit_line, emit_outcome, emit_records
from baywright.cli.render.count_records import (
    COUNT_HEADERS,
    COUNT_LINE_HEADERS,
    count_dict,
    count_line_dict,
    count_line_row,
    count_row,
)
from baywright.cli.render.labels import label_maps
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import InputError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.count import CountSpec
from baywright.spec.enums import CountStatus
from baywright.store import counting, partners
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import lots as lot_store


def counted_from_text(text: str) -> int:
    """Read a counted quantity, which may be zero but never negative."""
    quantity = Quantity.parse(text)
    if quantity.is_negative():
        raise InputError("a counted quantity cannot be negative", field="counted", value=text)
    return quantity.milli


def _open(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    location_code: str,
    note: str | None,
) -> tuple[counting.CycleCount, int, str]:
    """Open a count by location code, and report how many lines it took."""
    location = location_store.require_by_code(tx, location_code)
    spec = validate_spec(CountSpec, number=number, location_id=location.id, note=note)
    count = counting.open_count(tx, ids=ids, clock=clock, actor=actor, spec=spec)
    return count, len(counting.lines_of(tx, count.id)), location.code


def _record(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    item_sku: str,
    lot_code: str | None,
    counted: int,
    customer: str | None,
) -> counting.CycleCountLine:
    """Record one counted quantity against the line this item and lot occupy."""
    count = counting.require_by_number(tx, number)
    return counting.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        count_id=count.id,
        item_sku=item_sku,
        lot_code=lot_code,
        counted_milli=counted,
        customer=customer,
    )


def _post(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, number: str
) -> tuple[counting.CycleCount, int, int, int]:
    """Post the count and report its lines, corrections and net variance."""
    count = counting.require_by_number(tx, number)
    lines = counting.lines_of(tx, count.id)
    posted = counting.post(tx, ids=ids, clock=clock, actor=actor, count_id=count.id)
    return (
        posted,
        len(lines),
        *counting.posted_totals(tx, count.id),
    )


def _cancel(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, number: str
) -> counting.CycleCount:
    """Cancel the count with this number."""
    count = counting.require_by_number(tx, number)
    return counting.cancel(tx, ids=ids, clock=clock, actor=actor, count_id=count.id)


@click.group("count")
def count_group() -> None:
    """Cycle counts: what the shelf holds against the ledger."""


@count_group.command("open")
@click.option("--number", required=True, help="Number for this count, for example CNT-1.")
@click.option("--location", "location_code", required=True, help="Location code to count.")
@click.option("--note", default=None, help="Free text kept on the count.")
@click.pass_obj
def count_open(app: AppContext, number: str, location_code: str, note: str | None) -> int:
    """Snapshot a location into a new count."""
    count, lines, code = app.write(_open, number=number, location_code=location_code, note=note)
    emit_outcome(
        app,
        count,
        message=f"count {count.number} opened for {code}: {lines} lines",
        as_dict=count_dict,
    )
    return 0


@count_group.command("record")
@click.argument("number")
@ITEM_OPTION
@LOT_OPTION
@click.option("--customer", help="Owner code or unassigned for a shared balance.")
@click.option("--counted", required=True, help="Quantity found, for example 9 or 8.5.")
@click.pass_obj
def count_record(
    app: AppContext,
    number: str,
    item_sku: str,
    lot_code: str | None,
    counted: str,
    customer: str | None,
) -> int:
    """Record what was found on one line of a count."""
    line = app.write(
        _record,
        number=number,
        item_sku=item_sku,
        lot_code=lot_code,
        customer=customer,
        counted=counted_from_text(counted),
    )
    found = Quantity(line.counted_milli or 0)
    emit_outcome(
        app,
        line,
        message=(
            f"counted {item_sku} line {line.line_no}: "
            f"{found.format()} found, variance {Quantity(line.variance_milli or 0).format()}"
        ),
        as_dict=count_line_dict,
    )
    return 0


@count_group.command("post")
@click.argument("number")
@click.pass_obj
def count_post(app: AppContext, number: str) -> int:
    """Post a count, writing one correction per difference."""
    posted, lines, corrections, variance = app.write(_post, number=number)
    if app.json_output:
        emit_outcome(
            app,
            posted,
            message="",
            as_dict=lambda count: {
                **count_dict(count),
                "lines": lines,
                "corrections": corrections,
                "variance": Quantity(variance).format(),
            },
        )
        return 0
    emit_line(
        f"posted {posted.number}: {lines} lines, {corrections} corrections, "
        f"variance {Quantity(variance).format()}"
    )
    return 0


@count_group.command("show")
@click.argument("number")
@click.pass_obj
def count_show(app: AppContext, number: str) -> int:
    """Show a count, its lines, and the difference on each."""
    database = app.require_database()
    count = counting.require_by_number(database.read(), number)
    lines = counting.lines_of(database.read(), count.id)
    location = location_store.require(database.read(), count.location_id)
    skus = item_store.skus_by_id(database.read())
    lots = {lot.id: lot.code for lot in lot_store.list_lots(database.read())}
    owners = partners.codes_by_id(database.read())

    def owner(line: counting.CycleCountLine) -> str:
        return owners.get(line.owner_id or "", "unassigned")

    return show_document(
        app,
        key="count",
        headers=COUNT_HEADERS,
        header_row=count_row(count, location_label=location.code),
        header_dict=count_dict(count),
        line_headers=COUNT_LINE_HEADERS,
        lines=lines,
        line_row=lambda line: count_line_row(
            line,
            owner=owner(line),
            item_label=skus.get(line.item_id),
            lot_label=lots.get(line.lot_id or ""),
        ),
        line_dict=lambda line: {**count_line_dict(line), "owner": owner(line)},
    )


@count_group.command("list")
@click.option("--status", type=click.Choice([s.value for s in CountStatus]), default=None)
@LIMIT_OPTION
@click.pass_obj
def count_list(app: AppContext, status: str | None, limit: int) -> int:
    """List counts newest first."""
    database = app.require_database()
    found = counting.list_counts(
        database.read(),
        status=None if status is None else CountStatus(status),
        limit=limit,
    )
    codes, _ = label_maps(database.read())
    emit_records(
        app,
        found,
        key="counts",
        headers=COUNT_HEADERS,
        row=lambda count: count_row(count, location_label=codes.get(count.location_id)),
        as_dict=count_dict,
        empty="no cycle counts",
    )
    return 0


@count_group.command("cancel")
@click.argument("number")
@click.pass_obj
def count_cancel(app: AppContext, number: str) -> int:
    """Cancel a count that will not be finished."""
    count = app.write(_cancel, number=number)
    emit_outcome(
        app, count, message=f"count {count.number} is now {count.status.value}", as_dict=count_dict
    )
    return 0
