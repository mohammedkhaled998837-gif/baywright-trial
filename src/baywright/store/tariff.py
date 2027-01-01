"""Tariffs: one dated price per kind of thing, and the periods they are billed for.

Storage is priced per unit per day and handling per unit per document, but the
shape behind both is the same: a dated price that is never overwritten, a lookup
that answers "which price was in force on this day", a period that may only be
billed once and only after it has ended, and a total. Writing that shape once
means a new tariff cannot quietly bill the same period twice or price a period
with a rate that was not in force when it started.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.quantity import Quantity
from baywright.scaled import Rounding
from baywright.spec.enums import RecordStatus
from baywright.store import support

MILLI: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class Tariff:
    """Where one kind of tariff lives, and what to call it in a refusal."""

    table: str
    entity: str
    prefix: str
    kind_column: str
    cents_column: str
    duplicate: str


def set_rate(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    tariff: Tariff,
    kind: str,
    cents: int,
    currency: str,
    effective_from: date,
    status: RecordStatus,
) -> str:
    """Store one dated price, refusing a second one for the same kind and day."""
    existing = tx.query_one(
        f"SELECT id FROM {tariff.table} WHERE {tariff.kind_column} = ? "  # noqa: S608
        "AND effective_from = ?",
        (kind, effective_from.isoformat()),
    )
    if existing is not None:
        raise ConflictError(
            tariff.duplicate,
            **{tariff.kind_column: kind},
            effective_from=effective_from.isoformat(),
        )
    return support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table=tariff.table,
        prefix=tariff.prefix,
        values={
            tariff.kind_column: kind,
            tariff.cents_column: cents,
            "currency": currency,
            "effective_from": effective_from.isoformat(),
            "status": status.value,
        },
        detail={
            tariff.kind_column: kind,
            tariff.cents_column: cents,
            "effective_from": effective_from.isoformat(),
        },
    )


def rate_on(tx: Transaction, *, tariff: Tariff, kind: str, on: date) -> sqlite3.Row | None:
    """The price in force for this kind on this day, or ``None``."""
    return tx.query_one(
        f"SELECT * FROM {tariff.table} WHERE {tariff.kind_column} = ? "  # noqa: S608
        "AND effective_from <= ? AND status = ? ORDER BY effective_from DESC LIMIT 1",
        (kind, on.isoformat(), RecordStatus.ACTIVE.value),
    )


def rates(
    tx: Transaction, *, tariff: Tariff, kind: str | None, limit: int | None = None
) -> list[sqlite3.Row]:
    """Prices newest first, optionally narrowed to one kind."""
    support.check_page_size(limit)
    return tx.query_page(
        f"SELECT * FROM {tariff.table} "  # noqa: S608
        f"WHERE (? IS NULL OR {tariff.kind_column} = ?) "
        f"ORDER BY effective_from DESC, {tariff.kind_column} LIMIT ?",
        (
            kind,
            kind,
        ),
        limit=limit,
    )


def save_run(
    tx: Transaction,
    clock: Clock,
    source: str,
    start: date,
    end: date,
    missing: list[dict[str, str]],
) -> None:
    tx.execute(
        "INSERT INTO pricing_run VALUES(NULL,?,?,?,?,?)",
        (source, start.isoformat(), end.isoformat(), to_text(clock.now()), json.dumps(missing)),
    )


def gaps(
    tx: Transaction, source: str | None = None, start: date | None = None, end: date | None = None
) -> list[dict[str, str]]:
    """Only the latest run for each window can have work left to price."""
    rows = tx.query_all(
        """
        SELECT missing FROM pricing_run WHERE id IN (
          SELECT MAX(id) FROM pricing_run
          WHERE source=COALESCE(?,source) AND period_start=COALESCE(?,period_start)
            AND period_end=COALESCE(?,period_end) GROUP BY source,period_start,period_end)
        ORDER BY period_start,source
    """,
        (
            source,
            None if start is None else start.isoformat(),
            None if end is None else end.isoformat(),
        ),
    )
    return [gap for row in rows for gap in json.loads(row["missing"])]


def missing_rate(
    source: str, kind: str, customer: str | None, units: int, start: date, end: date
) -> dict[str, str]:
    return {
        "source": source,
        "kind": kind,
        "customer": customer or "unassigned",
        "quantity": Quantity(units).format(),
        "unit": "unit-days" if source == "storage" else "units",
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
    }


def warning(gap: dict[str, str]) -> str:
    return (
        f"no {gap['source']} rate for {gap['kind']}, {gap['customer']}: "
        f"{gap['quantity']} {gap['unit']}"
    )


def not_run(tx: Transaction, start: date, end: date) -> list[str]:
    found = {
        row["source"]
        for row in tx.query_all(
            "SELECT source FROM pricing_run WHERE period_start=? AND period_end=?",
            (start.isoformat(), end.isoformat()),
        )
    }
    return [
        f"{source} was not run: bay {command} run --from {start} --to {end}"
        for source, command in (("storage", "billing"), ("handling", "handling"))
        if source not in found
    ]


def check_period(
    tx: Transaction,
    *,
    charge_table: str,
    period_start: date,
    period_end: date,
    today: date,
    overlap: str,
) -> bool:
    """Refuse overlapping windows. An exact retry can fill only missing work."""
    if period_end <= period_start:
        raise ConflictError(
            "the period has to end after it starts",
            period_start=period_start.isoformat(),
            period_end=period_end.isoformat(),
        )
    if period_end > today + timedelta(days=1):
        raise ConflictError(
            "a period cannot be billed before it ends",
            period_start=period_start.isoformat(),
            period_end=period_end.isoformat(),
            today=today.isoformat(),
            hint="the period may run to the end of today at the latest",
        )
    billed = tx.query_one(
        f"SELECT period_start, period_end FROM {charge_table} "  # noqa: S608
        "WHERE period_start < ? AND period_end > ? LIMIT 1",
        (period_end.isoformat(), period_start.isoformat()),
    )
    if billed is not None:
        if (
            billed["period_start"] == period_start.isoformat()
            and billed["period_end"] == period_end.isoformat()
        ):
            return True
        raise ConflictError(
            overlap,
            period_start=period_start.isoformat(),
            period_end=period_end.isoformat(),
            billed_from=str(billed["period_start"]),
            billed_to=str(billed["period_end"]),
        )
    return False


def amount(cents_per_unit: int, *, quantity_milli: int) -> Money:
    """Price a thousandth-counted quantity at a per-unit price, rounding half up.

    Quantity is carried in thousandths so a part unit is exact, so the price of
    one unit has to be scaled back down by the same thousand. Rounding is half up
    because that is how this ledger rounds money everywhere.
    """
    return Money(cents_per_unit).scaled(
        numerator=quantity_milli, denominator=MILLI, rounding=Rounding.HALF_UP
    )


def total_of(amounts: list[Money]) -> Money:
    """The sum of issued amounts, with an empty period totalling zero."""
    return Money(sum(amount.cents for amount in amounts))
