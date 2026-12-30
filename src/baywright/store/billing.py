"""Storage billing: what holding stock in a location costs over a period.

The ledger already knows when stock arrived in a location and when it left, so a
storage charge is arithmetic over moves rather than a second record of what the
warehouse held. The billable quantity is quantity-days: one unit held for one day
is one, ten units held for three days are thirty, and a unit that arrived halfway
through the period counts from when it arrived.

A period is billed once. Two periods that overlap would bill the same days
twice, and a period that has not finished yet would bill days the warehouse has
not held stock for, so both are refused. A day starts at the warehouse's own
offset, not at UTC: the facility closes its books on its own midnight.

The rate that prices a charge is the one in force on the first day of the period.
A tariff that changes mid-period is therefore a mid-period cut-off, which is what
a customer can check against their contract; the alternative - pricing each day
at whatever rate applied that day - produces a total nobody can recompute from
the invoice.

Only placed stock is billed. Stock that has been received but not put away is
sitting on the dock, which is not a storage location and has no rate.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Final

from baywright.clock import Clock, from_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError, NotFoundError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.quantity import Quantity
from baywright.scaled import Rounding, whole_units
from baywright.spec.billing import StorageRateSpec
from baywright.spec.enums import LocationKind, RecordStatus
from baywright.store import support, tariff, tiers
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


def _offset(tx: Transaction) -> timedelta:
    """How far the warehouse's own day sits from UTC."""
    record = warehouse_store.get(tx)
    return timedelta(hours=0 if record is None else record.timezone_offset_hours)


def _day_start(moment: date, *, offset: timedelta = timedelta(0)) -> datetime:
    """The instant the warehouse's day begins, in UTC."""
    return datetime.combine(moment, time.min, tzinfo=timezone.utc) - offset


HeldKey = tuple[str, str, str | None, str | None]


def _held_key(row: sqlite3.Row) -> HeldKey:
    """The (location, item, lot, owner) a ledger row is about, lot absent when it has none."""
    return (
        str(row["location_id"]),
        str(row["item_id"]),
        support.text_or_none(row["lot_id"]),
        support.text_or_none(row["owner_id"]),
    )


def _quantity_days(tx: Transaction, *, start: datetime, end: datetime) -> dict[HeldKey, int]:
    """Milli-unit-days each placed (location, item, lot, owner) held over the window.

    Accrued in milli-unit-seconds so a move halfway through a day is exact, then
    rounded once to milli-unit-days. Moves before the window set the opening
    balance; moves inside it stop the clock, apply, and restart it.
    """
    rows = tx.query_all(
        "SELECT location_id, item_id, lot_id, owner_id, occurred_at, quantity_milli "
        "FROM stock_move WHERE location_id IS NOT NULL AND occurred_at < ? "
        "ORDER BY occurred_at, id",
        (to_text(end),),
    )
    held: dict[HeldKey, int] = {}
    since: dict[HeldKey, datetime] = {}
    accrued: dict[HeldKey, int] = {}
    for row in rows:
        key = _held_key(row)
        occurred_at = from_text(str(row["occurred_at"]))
        quantity = int(row["quantity_milli"])
        if occurred_at < start:
            held[key] = held.get(key, 0) + quantity
            since[key] = start
            continue
        previous = since.get(key, start)
        accrued[key] = accrued.get(key, 0) + held.get(key, 0) * int(
            (occurred_at - previous).total_seconds()
        )
        held[key] = held.get(key, 0) + quantity
        since[key] = occurred_at
    for key, quantity in held.items():
        previous = since.get(key, start)
        accrued[key] = accrued.get(key, 0) + quantity * int((end - previous).total_seconds())
    return {
        key: whole_units(
            Decimal(seconds) / Decimal(SECONDS_PER_DAY),
            scale=1,
            rounding=Rounding.HALF_UP,
            field="quantity_days",
        )
        for key, seconds in accrued.items()
    }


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
    offset = _offset(tx)
    tariff.check_period(
        tx,
        charge_table="storage_charge",
        period_start=period_start,
        period_end=period_end,
        today=(clock.now() + offset).date(),
        overlap="this period is already billed",
    )
    kinds = {
        str(row["id"]): LocationKind(str(row["kind"]))
        for row in tx.query_all("SELECT id, kind FROM location")
    }
    days = (period_end - period_start).days
    held = _quantity_days(
        tx,
        start=_day_start(period_start, offset=offset),
        end=_day_start(period_end, offset=offset),
    )
    issued: list[StorageCharge] = []
    for location_id, item_id, lot_id, owner_id in sorted(
        held, key=lambda key: tuple(value or "" for value in key)
    ):
        quantity_days = held[location_id, item_id, lot_id, owner_id]
        if quantity_days <= 0:
            continue
        kind = kinds.get(location_id)
        rate = None if kind is None else rate_on(tx, kind, period_start)
        if rate is None:
            continue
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
        issued.append(require_charge(tx, charge_id))
    return issued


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
        CHARGES + " WHERE (? IS NULL OR period_start = ?) AND (? IS NULL OR period_end = ?) "
        "ORDER BY period_start DESC, location_id, item_id LIMIT ?",
        (
            None if period_start is None else period_start.isoformat(),
            None if period_start is None else period_start.isoformat(),
            None if period_end is None else period_end.isoformat(),
            None if period_end is None else period_end.isoformat(),
        ),
        limit=limit,
    )
    return [_to_charge(row) for row in rows]


def total_of(issued: list[StorageCharge]) -> Money:
    """The sum of issued charges, with an empty period totalling zero."""
    return tariff.total_of([charge.amount for charge in issued])
