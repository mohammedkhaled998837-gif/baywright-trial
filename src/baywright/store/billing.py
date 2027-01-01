"""Storage billing: what holding stock in a location costs over a period.

The ledger already knows when stock arrived in a location and when it left, so a
storage charge is arithmetic over moves rather than a second record of what the
warehouse held. The billable quantity is quantity-days: one unit held for one day
is one, ten units held for three days are thirty, and a unit that arrived halfway
through the period counts from when it arrived.

A retry fills missing rate spans in the same period. Other overlapping windows
are refused. A day starts at the warehouse's own offset.

Each change of tariff starts a new line within the same billing period.

Only placed stock is billed. Stock that has been received but not put away is
sitting on the dock, which is not a storage location and has no rate.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Final

from baywright.clock import Clock, day_start, from_text, local_date, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError, NotFoundError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.quantity import Quantity
from baywright.scaled import Rounding, whole_units
from baywright.spec.billing import StorageRateSpec
from baywright.spec.enums import LocationKind, RecordStatus
from baywright.store import partners, support, tariff, tiers
from baywright.store import warehouse as warehouse_store
from baywright.store.tiers import RateTier, price_of, tiers_of

RATE_PREFIX: Final[str] = "srt"
TARIFF: Final[tariff.Tariff] = tariff.Tariff(
    table="storage_rate",
    entity="storage rate",
    prefix=RATE_PREFIX,
    kind_column="location_kind",
    cents_column="cents_per_unit_day",
    duplicate="this kind of location already has a rate from that date",
)
CHARGE_PREFIX: Final[str] = "stc"
SECONDS_PER_DAY: Final[int] = 86400
MILLI: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class StorageRate:
    """What one location kind charges per unit per day, from a date."""

    id: str
    location_kind: LocationKind
    cents_per_unit_day: int
    currency: str
    effective_from: date
    status: RecordStatus
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class StorageCharge:
    """One issued storage line: a period, a place, a quantity-days and its price."""

    id: str
    period_start: date
    period_end: date
    days: int
    location_id: str
    item_id: str
    lot_id: str | None
    quantity_days_milli: int
    cents_per_unit_day: int
    currency: str
    amount: Money
    owner_id: str | None = None
    owner: str | None = None
    segment_start: date | None = None
    segment_end: date | None = None
    rate_id: str | None = None
    receipt_id: str = ""
    created_at: str = ""


def _row_of(tx: Transaction, table: str, identifier: str, entity: str) -> sqlite3.Row:
    """One stored row of this module's tables, or a typed not-found error."""
    return support.require_row(tx, table=table, identifier=identifier, entity=entity)


def _to_rate(row: sqlite3.Row) -> StorageRate:
    return StorageRate(
        id=str(row["id"]),
        location_kind=LocationKind(str(row["location_kind"])),
        cents_per_unit_day=int(row["cents_per_unit_day"]),
        currency=str(row["currency"]),
        effective_from=date.fromisoformat(str(row["effective_from"])),
        status=RecordStatus(str(row["status"])),
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
    )


def _to_charge(row: sqlite3.Row) -> StorageCharge:
    return StorageCharge(
        id=str(row["id"]),
        period_start=date.fromisoformat(str(row["period_start"])),
        period_end=date.fromisoformat(str(row["period_end"])),
        days=int(row["days"]),
        location_id=str(row["location_id"]),
        item_id=str(row["item_id"]),
        lot_id=support.text_or_none(row["lot_id"]),
        quantity_days_milli=int(row["quantity_days_milli"]),
        cents_per_unit_day=int(row["cents_per_unit_day"]),
        currency=str(row["currency"]),
        amount=Money(int(row["amount_cents"])),
        owner_id=support.text_or_none(row["owner_id"]),
        owner=support.text_or_none(row["owner"]),
        segment_start=date.fromisoformat(str(row["segment_start"] or row["period_start"])),
        segment_end=date.fromisoformat(str(row["segment_end"] or row["period_end"])),
        rate_id=support.text_or_none(row["rate_id"]),
        receipt_id=row["receipt_id"],
        created_at=row["created_at"],
    )


def set_rate(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, spec: StorageRateSpec
) -> StorageRate:
    """Add a storage tariff, refusing a second one for the same kind and date."""
    rate_id = tariff.set_rate(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        tariff=TARIFF,
        kind=spec.location_kind.value,
        cents=spec.cents_per_unit_day,
        currency=spec.currency,
        effective_from=spec.effective_from,
        status=spec.status,
    )
    return require_rate(tx, rate_id)


def require_rate(tx: Transaction, rate_id: str) -> StorageRate:
    """The tariff with this identifier, or a typed not-found error."""
    return _to_rate(_row_of(tx, "storage_rate", rate_id, "storage rate"))


def list_rates(
    tx: Transaction, *, kind: LocationKind | None = None, limit: int | None = None
) -> list[StorageRate]:
    """Tariffs newest first, optionally narrowed to one location kind."""
    rows = tariff.rates(tx, tariff=TARIFF, kind=support.enum_value(kind), limit=limit)
    return [_to_rate(row) for row in rows]


def set_tier(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    kind: LocationKind,
    effective_from: date,
    up_to: Quantity | None,
    cents_per_unit_day: int,
) -> RateTier:
    """Add one block to the tariff in force for this kind from this day."""
    rate = rate_on(tx, kind, effective_from)
    if rate is None:
        raise ConflictError(
            "there is no storage rate for this kind from that day",
            location_kind=kind.value,
            effective_from=effective_from.isoformat(),
            hint="set the rate first with 'bay billing rate set'",
        )
    existing = tx.query_one(
        "SELECT id FROM storage_rate_tier WHERE rate_id = ? AND up_to_milli IS ?",
        (rate.id, None if up_to is None else up_to.milli),
    )
    if existing is not None:
        raise ConflictError(
            "this tariff already has a block up to that point",
            location_kind=kind.value,
            up_to="no limit" if up_to is None else up_to.format(),
        )
    tier_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="storage_rate_tier",
        prefix=tiers.TIER_PREFIX,
        values={
            "rate_id": rate.id,
            "up_to_milli": None if up_to is None else up_to.milli,
            "cents_per_unit_day": cents_per_unit_day,
        },
        detail={
            "location_kind": kind.value,
            "up_to": "no limit" if up_to is None else up_to.format(),
            "cents_per_unit_day": cents_per_unit_day,
        },
    )
    return tiers.require_tier(tx, tier_id)


def rate_on(tx: Transaction, kind: LocationKind, on: date) -> StorageRate | None:
    """The tariff in force for this kind of location on this date, or ``None``."""
    row = tariff.rate_on(tx, tariff=TARIFF, kind=kind.value, on=on)
    return None if row is None else _to_rate(row)


HeldKey = tuple[str, str, str | None, str | None]


def _held_key(row: sqlite3.Row) -> HeldKey:
    """The (location, item, lot, owner) a ledger row is about, lot absent when it has none."""
    return (
        str(row["location_id"]),
        str(row["item_id"]),
        support.text_or_none(row["lot_id"]),
        support.text_or_none(row["owner_id"]),
    )


def stretches(
    tx: Transaction,
    *,
    start: datetime,
    end: datetime,
    adjusted: HeldKey | None = None,
    arrival: datetime | None = None,
    receipt_id: str = "",
    priced_at: str | None = None,
) -> dict[HeldKey, list[tuple[datetime, datetime, int]]]:
    """Stock stretches each placed (location, item, lot, owner) held over the window.

    Accrued in milli-unit-seconds so a move halfway through a day is exact, then
    rounded once to milli-unit-days. Moves before the window set the opening
    balance; moves inside it stop the clock, apply, and restart it.
    """
    rows = tx.query_all(
        """
        WITH included AS (
            SELECT * FROM owned_move WHERE (?<>'' AND receipt_id=?1)
             OR (?1='' AND (? IS NULL OR assigned_at IS NULL OR assigned_at<=?2))
        ), placements AS (
            SELECT id, ROW_NUMBER() OVER (
                PARTITION BY location_id,item_id,lot_id,owner_id ORDER BY occurred_at,id
            ) AS position
            FROM included WHERE quantity_milli>0 AND location_id IS NOT NULL
        ), movements AS (
            SELECT m.location_id,m.item_id,m.lot_id,m.owner_id,m.quantity_milli,m.id,
                   CASE WHEN p.position=1
                        THEN COALESCE(CASE WHEN m.location_id=? AND m.item_id=? AND m.lot_id IS ?
                                  AND m.owner_id IS ? THEN ? END, a.arrived_at, m.occurred_at)
                        ELSE m.occurred_at END AS effective
            FROM included m LEFT JOIN placements p ON p.id=m.id
            LEFT JOIN lot_start a ON a.lot_id=m.lot_id AND m.reference_type='putaway'
            WHERE m.location_id IS NOT NULL
        )
        SELECT *,effective AS occurred_at FROM movements WHERE effective < ? ORDER BY effective,id
        """,
        (
            receipt_id,
            priced_at,
            *(adjusted or (None, None, None, None)),
            None if arrival is None else to_text(arrival),
            to_text(end),
        ),
    )
    held: dict[HeldKey, int] = {}
    since: dict[HeldKey, datetime] = {}
    spans: dict[HeldKey, list[tuple[datetime, datetime, int]]] = {}
    for row in rows:
        key = _held_key(row)
        occurred = max(start, from_text(str(row["occurred_at"])))
        previous = since.get(key, start)
        quantity = held.get(key, 0)
        if occurred > previous:
            spans.setdefault(key, []).append((previous, occurred, quantity))
        held[key] = quantity + int(row["quantity_milli"])
        since[key] = occurred
    for key, quantity in held.items():
        spans.setdefault(key, []).append((since[key], end, quantity))
    return spans


def quantity_days(
    tx: Transaction,
    *,
    start: datetime,
    end: datetime,
    adjusted: HeldKey | None = None,
    arrival: datetime | None = None,
    by: int = 0,
    receipt_id: str = "",
    priced_at: str | None = None,
) -> dict[HeldKey, int]:
    """Apply a replacement difference only during occupied intervals."""
    usage = {}
    for key, spans in stretches(
        tx,
        start=start,
        end=end,
        adjusted=adjusted,
        arrival=arrival,
        receipt_id=receipt_id,
        priced_at=priced_at,
    ).items():
        seconds = 0
        for left, right, quantity in spans:
            units = max(0, quantity + by) if key == adjusted and quantity > 0 else quantity
            seconds += units * int((right - left).total_seconds())
        usage[key] = milli_days(seconds)
    return usage


def milli_days(milli_seconds: int) -> int:
    """Round the accrued milli-unit-seconds once, at the end of each rate span."""
    return whole_units(
        Decimal(milli_seconds) / Decimal(SECONDS_PER_DAY),
        scale=1,
        rounding=Rounding.HALF_UP,
        field="quantity_days",
    )


def first_placement(tx: Transaction, key: HeldKey, line: StorageCharge) -> datetime | None:
    """The first units on the shelf determine when a free period can begin."""
    row = tx.query_one(
        """
        SELECT COALESCE(a.arrived_at,m.occurred_at) AS stamp
        FROM owned_move m LEFT JOIN lot_start a ON a.lot_id=m.lot_id AND m.reference_type='putaway'
        WHERE m.location_id=? AND m.item_id=? AND m.lot_id IS ? AND m.owner_id IS ?
        AND ((?<>'' AND m.receipt_id=?5) OR (?5='' AND (m.assigned_at IS NULL OR m.assigned_at<=?)))
        AND quantity_milli>0 ORDER BY m.occurred_at,m.id LIMIT 1
    """,
        (*key, line.receipt_id, line.created_at),
    )
    return None if row is None else from_text(row["stamp"])


def run(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    period_start: date,
    period_end: date,
) -> list[StorageCharge]:
    """Price the storage held over a period and issue one charge per owner, place, item and lot."""
    offset = warehouse_store.offset_hours(tx)
    retry = tariff.check_period(
        tx,
        charge_table="storage_charge",
        period_start=period_start,
        period_end=period_end,
        today=local_date(clock, offset_hours=offset),
        overlap="this period is already billed",
    )
    kinds = {
        str(row["id"]): LocationKind(str(row["kind"]))
        for row in tx.query_all("SELECT id, kind FROM location")
    }
    issued: list[StorageCharge] = []
    missing: list[dict[str, str]] = []
    codes = partners.codes_by_id(tx)
    # A missing tariff can only precede the first rate. A retry must leave all
    # priced spans intact, including subsequently corrected quantities.
    covered = {
        row["kind"]: date.fromisoformat(row["first_day"])
        for row in tx.query_all(
            """SELECT l.kind,MIN(COALESCE(c.segment_start,c.period_start)) AS first_day
           FROM storage_charge c JOIN location l ON l.id=c.location_id
           WHERE c.period_start=? AND c.period_end=? GROUP BY l.kind""",
            (period_start.isoformat(), period_end.isoformat()),
        )
    }
    for kind in sorted(set(kinds.values()), key=lambda k: k.value):
        until = covered.get(kind.value, period_end)
        if until <= period_start:
            continue
        spans = segments(tx, kind, period_start, until)
        first = spans[0][0] if spans else until
        if first > period_start:
            totals: dict[str, int] = {}
            for key, qty in quantity_days(
                tx,
                start=day_start(period_start, offset_hours=offset),
                end=day_start(first, offset_hours=offset),
            ).items():
                if kinds.get(key[0]) == kind and qty > 0:
                    customer = codes.get(key[3] or "", "unassigned")
                    totals[customer] = totals.get(customer, 0) + qty
            missing.extend(
                tariff.missing_rate("storage", kind.value, code, qty, period_start, period_end)
                for code, qty in sorted(totals.items())
            )
        usage = [
            quantity_days(
                tx,
                start=day_start(start, offset_hours=offset),
                end=day_start(end, offset_hours=offset),
            )
            for start, end, _ in spans
        ]
        # Keep the other rate spans for a priced stock line, even when its
        # first day is later corrected across a tariff boundary.
        keys = {
            key
            for held in usage
            for key, value in held.items()
            if value > 0 and kinds.get(key[0]) == kind
        }
        for (start, end, rate), held in zip(spans, usage, strict=True):
            issued.extend(
                save_charge(
                    tx,
                    ids=ids,
                    clock=clock,
                    actor=actor,
                    period_start=period_start,
                    period_end=period_end,
                    start=start,
                    end=end,
                    rate=rate,
                    key=key,
                    quantity_days=max(0, held.get(key, 0)),
                )
                for key in sorted(keys, key=lambda k: tuple(value or "" for value in k))
            )
    if retry and not issued and not missing:
        raise ConflictError("this period is already billed")
    tariff.save_run(tx, clock, "storage", period_start, period_end, missing)
    return issued


def segments(
    tx: Transaction, kind: LocationKind, start: date, end: date
) -> list[tuple[date, date, StorageRate]]:
    """Partition a half-open service period only at changes for this location kind."""
    boundaries = [
        start,
        *sorted(
            r.effective_from
            for r in list_rates(tx, kind=kind)
            if r.status == RecordStatus.ACTIVE and start < r.effective_from < end
        ),
        end,
    ]
    result = []
    for left, right in zip(boundaries[:-1], boundaries[1:], strict=True):
        rate = rate_on(tx, kind, left)
        if rate is not None:
            result.append((left, right, rate))
    return result


def save_charge(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    period_start: date,
    period_end: date,
    start: date,
    end: date,
    rate: StorageRate,
    key: HeldKey,
    quantity_days: int,
) -> StorageCharge:
    location_id, item_id, lot_id, owner_id = key
    days = (end - start).days
    amount = price_of(
        quantity_days_milli=quantity_days,
        cents_per_unit_day=rate.cents_per_unit_day,
        tiers=tiers_of(tx, rate.id),
    )
    charge_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="storage_charge",
        prefix=CHARGE_PREFIX,
        values={
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "days": days,
            "segment_start": start.isoformat(),
            "segment_end": end.isoformat(),
            "rate_id": rate.id,
            "location_id": location_id,
            "item_id": item_id,
            "lot_id": lot_id,
            "owner_id": owner_id,
            "quantity_days_milli": quantity_days,
            "cents_per_unit_day": rate.cents_per_unit_day,
            "currency": rate.currency,
            "amount_cents": amount.cents,
        },
        detail={
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "location_id": location_id,
            "owner_id": owner_id,
            "amount": amount.format(),
            "currency": rate.currency,
        },
    )
    return require_charge(tx, charge_id)


CHARGES = (
    "SELECT c.*, p.code AS owner FROM storage_charge c LEFT JOIN partner p ON p.id = c.owner_id"
)


def require_charge(tx: Transaction, charge_id: str) -> StorageCharge:
    """The charge with this identifier, or a typed not-found error."""
    row = tx.query_one(CHARGES + " WHERE c.id = ?", (charge_id,))
    if row is None:
        raise NotFoundError("storage charge does not exist", charge_id=charge_id)
    return _to_charge(row)


def charges(
    tx: Transaction,
    *,
    period_start: date | None = None,
    period_end: date | None = None,
    limit: int | None = None,
) -> list[StorageCharge]:
    """Issued charges, optionally narrowed to one period."""
    support.check_page_size(limit)
    rows = tx.query_page(
        CHARGES + " WHERE (?1 IS NULL OR period_start = ?1) AND (?2 IS NULL OR period_end = ?2) "
        "ORDER BY period_start DESC, location_id, item_id, segment_start LIMIT ?",
        (
            None if period_start is None else period_start.isoformat(),
            None if period_end is None else period_end.isoformat(),
        ),
        limit=limit,
    )
    return [_to_charge(row) for row in rows]


def total_of(issued: list[StorageCharge]) -> Money:
    """The sum of issued charges, with an empty period totalling zero."""
    return tariff.total_of([charge.amount for charge in issued])
