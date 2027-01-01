"""Handling charges: the work of receiving and shipping, priced from the ledger.

Storage is billed for time and handling for work. A receipt that was posted and a
shipment that left are both facts in the ledger, so a handling charge is arithmetic
over documents rather than a second record of what the warehouse did.

Each document takes the rate in force on its own warehouse day.
Each document can be priced once. An exact retry can pick up documents that
were waiting for rates.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from typing import Final

from baywright.clock import Clock, day_of, day_start, from_text, local_date, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.spec.enums import HandlingKind, MoveKind, ReceiptStatus, RecordStatus
from baywright.spec.handling import HandlingRateSpec
from baywright.store import support, tariff, warehouse

RATE_PREFIX: Final[str] = "hrt"
CHARGE_PREFIX: Final[str] = "hch"
TARIFF: Final[tariff.Tariff] = tariff.Tariff(
    table="handling_rate",
    entity="handling rate",
    prefix=RATE_PREFIX,
    kind_column="document_kind",
    cents_column="cents_per_unit",
    duplicate="this kind of document already has a handling rate from that date",
)
MILLI: Final[int] = 1000
SHIPMENT_REFERENCE: Final[str] = "order"


@dataclass(frozen=True, slots=True)
class HandlingRate:
    """What one unit costs to receive or to ship, from a date."""

    id: str
    document_kind: HandlingKind
    cents_per_unit: int
    currency: str
    effective_from: date
    status: RecordStatus


@dataclass(frozen=True, slots=True)
class HandlingCharge:
    """One issued line: a document, the units on it, and what they cost."""

    id: str
    period_start: date
    period_end: date
    document_kind: HandlingKind
    reference_id: str
    quantity_milli: int
    cents_per_unit: int
    currency: str
    amount: Money
    rate_parts: tuple[tuple[int, int], ...] = ()


def _to_rate(row: sqlite3.Row) -> HandlingRate:
    return HandlingRate(
        id=str(row["id"]),
        document_kind=HandlingKind(str(row["document_kind"])),
        cents_per_unit=int(row["cents_per_unit"]),
        currency=str(row["currency"]),
        effective_from=date.fromisoformat(str(row["effective_from"])),
        status=RecordStatus(str(row["status"])),
    )


def _to_charge(row: sqlite3.Row) -> HandlingCharge:
    return HandlingCharge(
        id=str(row["id"]),
        period_start=date.fromisoformat(str(row["period_start"])),
        period_end=date.fromisoformat(str(row["period_end"])),
        document_kind=HandlingKind(str(row["document_kind"])),
        reference_id=str(row["reference_id"]),
        quantity_milli=int(row["quantity_milli"]),
        cents_per_unit=int(row["cents_per_unit"]),
        currency=str(row["currency"]),
        amount=Money(int(row["amount_cents"])),
        rate_parts=tuple((int(q), int(p)) for q, p in json.loads(row["rate_parts"])),
    )


def set_rate(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, spec: HandlingRateSpec
) -> HandlingRate:
    """Add a handling tariff, refusing a second one for the same kind and date."""
    rate_id = tariff.set_rate(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        tariff=TARIFF,
        kind=spec.document_kind.value,
        cents=spec.cents_per_unit,
        currency=spec.currency,
        effective_from=spec.effective_from,
        status=spec.status,
    )
    return _to_rate(
        support.require_row(tx, table="handling_rate", identifier=rate_id, entity="handling rate")
    )


def list_rates(
    tx: Transaction, *, kind: HandlingKind | None = None, limit: int | None = None
) -> list[HandlingRate]:
    """Tariffs newest first, optionally narrowed to one kind of document."""
    rows = tariff.rates(tx, tariff=TARIFF, kind=support.enum_value(kind), limit=limit)
    return [_to_rate(row) for row in rows]


def rate_on(tx: Transaction, kind: HandlingKind, on: date) -> HandlingRate | None:
    """The tariff in force for this kind of document on this date, or ``None``."""
    row = tariff.rate_on(tx, tariff=TARIFF, kind=kind.value, on=on)
    return None if row is None else _to_rate(row)


def _documents(
    tx: Transaction, *, kind: HandlingKind, start: datetime, end: datetime
) -> list[tuple[str, int, datetime]]:
    """Every document of this kind that happened in the window, with its units."""
    if kind is HandlingKind.RECEIPT:
        rows = tx.query_all(
            "SELECT receipt.id AS id, receipt.posted_at AS stamp, "
            "COALESCE((SELECT SUM(line.quantity_milli) FROM receipt_line line "
            "WHERE line.receipt_id = receipt.id), 0) AS quantity_milli "
            "FROM receipt WHERE receipt.status = ? AND receipt.posted_at >= ? "
            "AND receipt.posted_at < ? ORDER BY receipt.number",
            (ReceiptStatus.POSTED.value, to_text(start), to_text(end)),
        )
    else:
        rows = tx.query_all(
            "SELECT reference_id AS id, MIN(occurred_at) AS stamp, "
            "-SUM(quantity_milli) AS quantity_milli "
            "FROM stock_move WHERE kind = ? AND reference_type = ? AND occurred_at >= ? "
            "AND occurred_at < ? GROUP BY reference_id ORDER BY reference_id",
            (MoveKind.SHIPMENT.value, SHIPMENT_REFERENCE, to_text(start), to_text(end)),
        )
    return [
        (str(row["id"]), int(row["quantity_milli"]), from_text(row["stamp"]))
        for row in rows
        if row["quantity_milli"]
    ]


@dataclass(frozen=True, slots=True)
class Price:
    """Keep a single document on the bill, even if its lots arrived at different rates."""

    currency: str
    parts: tuple[tuple[int, int], ...]

    @property
    def amount(self) -> Money:
        return tariff.total_of([tariff.amount(rate, quantity_milli=q) for q, rate in self.parts])

    def encoded(self) -> str:
        return json.dumps(self.parts)


def document_price(
    tx: Transaction,
    kind: HandlingKind,
    reference: str,
    units: int,
    stamp: datetime,
    *,
    unrated: list[int] | None = None,
) -> Price | None:
    """Price each receipt lot on its own day, leaving other lots at the posted date."""
    offset = warehouse.offset_hours(tx)
    groups = [(stamp, units)]
    if kind is HandlingKind.RECEIPT:
        rows = tx.query_all(
            """SELECT COALESCE(a.arrived_at, r.posted_at) AS stamp, SUM(m.quantity_milli) AS qty
            FROM stock_move m JOIN receipt r ON r.id=m.reference_id
            LEFT JOIN lot_start a ON a.lot_id=m.lot_id
            WHERE m.reference_type='receipt' AND m.reference_id=?
            GROUP BY stamp ORDER BY stamp""",
            (reference,),
        )
        if rows:
            groups = [(from_text(r["stamp"]), int(r["qty"])) for r in rows]
    total = sum(q for _, q in groups)
    counts: dict[int, int] = {}
    currency = ""
    accrued = previous = 0
    for moment, qty in groups:
        rate = rate_on(tx, kind, day_of(moment, offset_hours=offset))
        if rate is None:
            if unrated is None:
                return None
            unrated.append(qty)
            continue
        if currency and rate.currency != currency:
            raise ConflictError("the rates for a receipt must use the same currency")
        currency = rate.currency
        # A manually corrected document count is shared in the original proportions.
        accrued += qty
        through = (units * accrued + total // 2) // total
        counts[rate.cents_per_unit] = counts.get(rate.cents_per_unit, 0) + through - previous
        previous = through
    if unrated:
        return None
    return Price(currency, tuple((q, p) for p, q in counts.items() if q))


def run(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    period_start: date,
    period_end: date,
) -> list[HandlingCharge]:
    """Price the handling of one period and issue one charge per document."""
    offset = warehouse.offset_hours(tx)
    retry = tariff.check_period(
        tx,
        charge_table="handling_charge",
        period_start=period_start,
        period_end=period_end,
        today=local_date(clock, offset_hours=offset),
        overlap="this period overlaps one already billed",
    )
    start = day_start(period_start, offset_hours=offset)
    end = day_start(period_end, offset_hours=offset)
    issued: list[HandlingCharge] = []
    totals: dict[tuple[str, str], int] = {}
    for kind in (HandlingKind.RECEIPT, HandlingKind.SHIPMENT):
        for reference_id, quantity_milli, stamp in _documents(tx, kind=kind, start=start, end=end):
            billed = tx.query_one(
                "SELECT id FROM handling_charge WHERE document_kind = ? AND reference_id = ?",
                (kind.value, reference_id),
            )
            if billed is not None:
                continue
            unrated: list[int] = []
            price = document_price(tx, kind, reference_id, quantity_milli, stamp, unrated=unrated)
            if price is None:
                owner = tx.query_one(
                    """SELECT p.code FROM receipt r JOIN partner p ON p.id=r.customer_id
                       WHERE r.id=? UNION ALL SELECT p.code FROM outbound_order o
                       JOIN partner p ON p.id=o.customer_id WHERE o.id=?""",
                    (reference_id, reference_id),
                )
                key = kind.value, "unassigned" if owner is None else owner["code"]
                totals[key] = totals.get(key, 0) + sum(unrated)
                continue
            amount = price.amount
            charge_id = support.audited_insert(
                tx,
                ids=ids,
                clock=clock,
                actor=actor,
                table="handling_charge",
                prefix=CHARGE_PREFIX,
                values={
                    "period_start": period_start.isoformat(),
                    "period_end": period_end.isoformat(),
                    "document_kind": kind.value,
                    "reference_id": reference_id,
                    "quantity_milli": quantity_milli,
                    "cents_per_unit": price.parts[0][1],
                    "currency": price.currency,
                    "rate_parts": price.encoded(),
                    "amount_cents": amount.cents,
                },
                detail={
                    "document_kind": kind.value,
                    "reference_id": reference_id,
                    "quantity": f"{quantity_milli / MILLI:.3f}",
                    "amount": amount.format(),
                },
            )
            issued.append(
                _to_charge(
                    support.require_row(
                        tx,
                        table="handling_charge",
                        identifier=charge_id,
                        entity="handling charge",
                    )
                )
            )
    missing = [
        tariff.missing_rate("handling", doc, customer, qty, period_start, period_end)
        for (doc, customer), qty in sorted(totals.items())
    ]
    if retry and not issued and not missing:
        raise ConflictError("this period overlaps one already billed")
    tariff.save_run(tx, clock, "handling", period_start, period_end, missing)
    return issued


def charges(
    tx: Transaction,
    *,
    period_start: date | None = None,
    period_end: date | None = None,
    limit: int | None = None,
) -> list[HandlingCharge]:
    """Issued handling charges, optionally narrowed to one period."""
    support.check_page_size(limit)
    rows = tx.query_page(
        "SELECT * FROM handling_charge "
        "WHERE (?1 IS NULL OR period_start = ?1) AND (?2 IS NULL OR period_end = ?2) "
        "ORDER BY period_start DESC, document_kind, reference_id LIMIT ?",
        (
            None if period_start is None else period_start.isoformat(),
            None if period_end is None else period_end.isoformat(),
        ),
        limit=limit,
    )
    return [_to_charge(row) for row in rows]


def total_of(issued: list[HandlingCharge]) -> Money:
    """The sum of issued charges, with an empty period totalling zero."""
    return tariff.total_of([charge.amount for charge in issued])


def priced_documents(tx: Transaction, *, kind: HandlingKind) -> set[str]:
    """The documents of one kind a handling charge already covers, by their id.

    A charge names the document it was priced from, so the set of priced documents is the
    set of ids the charges point at. It is read this way rather than the other way round
    because a document that was priced twice would still be one id, and a question about
    what is still unpaid work wants the ids, not the charges.
    """
    rows = tx.query_all(
        "SELECT reference_id FROM handling_charge WHERE document_kind = ?", (kind.value,)
    )
    return {str(row["reference_id"]) for row in rows}
