"""Reprice the service, then post only the change to a live bill.

A storage correction covers the rate spans of one owner, place, item and lot
in a single billing run. Issued lines stay intact. The current charges and
their terms are the starting point for the next correction.
"""

from __future__ import annotations

import json
import shlex
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from baywright.clock import Clock, day_start, from_text, local_date, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money, Rounding
from baywright.quantity import Quantity
from baywright.spec.enums import HandlingKind, LocationKind
from baywright.store import (
    actions,
    audit,
    balance,
    billing,
    credit_notes,
    handling,
    invoicing,
    tiers,
    warehouse,
)


@dataclass(frozen=True, slots=True)
class Terms:
    quantity: Quantity | None = None
    start: date | None = None
    free_days: int | None = None
    discount: int | None = None
    minimum: Money | None = None

    by: Quantity | None = None

    def validate(self, today: date) -> None:
        if self.by is not None and self.quantity is not None:
            raise ConflictError("choose either --by or --quantity")
        if self.quantity is not None and self.quantity.milli < 0:
            raise ConflictError("quantity cannot be negative")
        if self.start is not None and self.start > today:
            raise ConflictError("a start day cannot be in the future")
        if self.minimum is not None and self.minimum.cents < 0:
            raise ConflictError("minimum cannot be negative")
        if self.free_days is not None and self.free_days < 0:
            raise ConflictError("free days cannot be negative")
        if self.discount is not None and not 0 <= self.discount <= 10000:
            raise ConflictError("discount must be between 0 and 100 percent")


@dataclass(frozen=True, slots=True)
class Revision:
    charge: str
    before: Money
    after: Money
    invoice: str | None

    @property
    def change(self) -> Money:
        return self.after - self.before


def _terms(tx: Transaction, anchor: str, requested: Terms) -> Terms:
    row = tx.query_one(
        """
        INSERT INTO storage_terms VALUES (?,?,?,COALESCE(?4,0),COALESCE(?5,0),COALESCE(?6,0),?7)
        ON CONFLICT(charge_id) DO UPDATE SET
        quantity_milli=CASE WHEN ?7 IS NULL THEN COALESCE(?2,quantity_milli) END,
        by_milli=CASE WHEN ?2 IS NULL THEN COALESCE(?7,by_milli) END,
        starts_on=COALESCE(excluded.starts_on,starts_on),
        free_days=COALESCE(?4,free_days),discount_points=COALESCE(?5,discount_points),
        minimum_cents=COALESCE(?6,minimum_cents)
        RETURNING *""",
        (
            anchor,
            None if requested.quantity is None else requested.quantity.milli,
            None if requested.start is None else requested.start.isoformat(),
            requested.free_days,
            requested.discount,
            None if requested.minimum is None else requested.minimum.cents,
            None if requested.by is None else requested.by.milli,
        ),
    )
    if row is None:
        raise ConflictError("could not read storage terms")
    return Terms(
        None if row["quantity_milli"] is None else Quantity(row["quantity_milli"]),
        None if row["starts_on"] is None else date.fromisoformat(row["starts_on"]),
        row["free_days"],
        row["discount_points"],
        Money(row["minimum_cents"]),
        None if row["by_milli"] is None else Quantity(row["by_milli"]),
    )


def _usage(tx: Transaction, line: billing.StorageCharge, terms: Terms) -> int:
    left = line.segment_start or line.period_start
    end = line.segment_end or line.period_end
    offset = warehouse.offset_hours(tx)
    key = (line.location_id, line.item_id, line.lot_id, line.owner_id)
    arrival = day_start(terms.start, offset_hours=offset) if terms.start else None
    placement = arrival or billing.first_placement(tx, key, line)
    if terms.free_days:
        start = (
            max(line.period_start, warehouse.calendar_day(tx, placement))
            if placement
            else line.period_start
        )
        if terms.free_days >= (end - start).days:
            return 0
        left = max(left, start + timedelta(days=terms.free_days))
    if terms.quantity is not None:
        begin = day_start(left, offset_hours=offset)
        if placement is not None:
            begin = max(begin, placement)
        seconds = int((day_start(end, offset_hours=offset) - begin).total_seconds())
        return billing.milli_days(terms.quantity.milli * max(0, seconds))
    held = billing.quantity_days(
        tx,
        start=day_start(left, offset_hours=offset),
        end=day_start(end, offset_hours=offset),
        adjusted=key,
        arrival=arrival,
        receipt_id=line.receipt_id,
        priced_at=line.created_at,
        by=0 if terms.by is None else terms.by.milli,
    )
    return max(0, held.get(key, 0))


def _check_constant(
    tx: Transaction, line: billing.StorageCharge, charge: str, quantity: Quantity, reason: str
) -> None:
    offset = warehouse.offset_hours(tx)
    key = (line.location_id, line.item_id, line.lot_id, line.owner_id)
    spans = billing.stretches(
        tx,
        start=day_start(line.period_start, offset_hours=offset),
        end=day_start(line.period_end, offset_hours=offset),
        receipt_id=line.receipt_id,
        priced_at=line.created_at,
    ).get(key, [])
    # An initial empty interval before first placement is already excluded by _usage.
    if spans and spans[0][2] == 0:
        first = billing.first_placement(tx, key, line)
        if first is not None and first >= spans[0][0]:
            spans = spans[1:]
    if len({units for _, _, units in spans}) <= 1:
        return

    def local(stamp: datetime) -> str:
        return (stamp + timedelta(hours=offset)).strftime("%Y-%m-%d %H:%M")

    details = ", ".join(
        f"{local(left)} to {local(right)}: {Quantity(units).format()}"
        for left, right, units in spans
    )
    held = {units for _, _, units in spans if units}
    difference, explanation = "DIFFERENCE", ""
    if len(held) == 1:
        difference = Quantity(quantity.milli - held.pop()).format()
    else:
        # Only the clerk knows which of these quantities the count belongs to.
        explanation = (
            "DIFFERENCE is the counted quantity minus the quantity above "
            "for the stretch that was counted: "
        )
    raise ConflictError(
        f"stock changed during this period ({details})",
        hint=f"{explanation}bay billing correct {charge} --by {difference} "
        f"--reason {shlex.quote(reason)}",
    )


def _group(tx: Transaction, charge: str) -> list[billing.StorageCharge]:
    rows = tx.query_all(
        """
        SELECT s.id FROM storage_charge s JOIN storage_charge original
        ON s.period_start=original.period_start AND s.period_end=original.period_end
        AND s.location_id=original.location_id AND s.item_id=original.item_id
        AND s.lot_id IS original.lot_id AND s.owner_id IS original.owner_id
        AND s.receipt_id=original.receipt_id WHERE original.id=? ORDER BY s.segment_start,s.id""",
        (charge,),
    )
    return [billing.require_charge(tx, r["id"]) for r in rows]


def _storage(
    tx: Transaction, lines: list[billing.StorageCharge], requested: Terms, stamp: str
) -> Money:
    # The earliest priced span remains the anchor if a missing earlier
    # rate is supplied after the first run.
    anchor = min(lines, key=lambda line: line.created_at)
    terms = _terms(tx, anchor.id, requested)
    if (
        requested.by is None
        and requested.quantity is None
        and requested.start is None
        and requested.free_days is None
    ):
        usage = [line.quantity_days_milli for line in lines]
    else:
        usage = [_usage(tx, line, terms) for line in lines]
    prices = [
        tiers.price_of(
            quantity_days_milli=units,
            cents_per_unit_day=line.cents_per_unit_day,
            tiers=tiers.tiers_of(tx, line.rate_id) if line.rate_id else [],
        )
        for line, units in zip(lines, usage, strict=True)
    ]
    # Round the cumulative discounted amount so the total rounds only once.
    gross = Money(0)
    previous = Money(0)
    for i, (line, units, price) in enumerate(zip(lines, usage, prices, strict=True)):
        gross += price
        net = gross.scaled(10000 - (terms.discount or 0), 10000, rounding=Rounding.HALF_UP)
        if i == len(lines) - 1 and terms.minimum is not None:
            net = Money(max(net.cents, terms.minimum.cents))
        tx.execute(
            "UPDATE storage_charge SET quantity_days_milli=?, amount_cents=?,updated_at=? "
            "WHERE id=?",
            (units, net.cents - previous.cents, stamp, line.id),
        )
        previous = net
    return previous


def _handling(
    tx: Transaction, charge: str, terms: Terms, stamp: str, *, received_lot: bool
) -> tuple[Money, Money]:
    row = tx.query_one("SELECT * FROM handling_charge WHERE id=?", (charge,))
    if row is None:
        raise ConflictError("no charge has that ID", charge=charge)
    if terms.by is not None:
        raise ConflictError("--by applies only to storage")
    if any(option is not None for option in (terms.free_days, terms.discount, terms.minimum)):
        raise ConflictError("free days, discount and minimum apply to storage charges")
    units = row["quantity_milli"] if terms.quantity is None else terms.quantity.milli
    if units <= 0:
        raise ConflictError("handling quantity must be positive")
    kind = HandlingKind(row["document_kind"])
    refresh_parts = (
        kind is HandlingKind.RECEIPT and not terms.start and len(json.loads(row["rate_parts"])) > 1
    )
    if received_lot or refresh_parts:
        found = handling.document_price(tx, kind, row["reference_id"], units, from_text(stamp))
        if found is None or found.currency != row["currency"]:
            raise ConflictError("no matching handling rate on the corrected day")
        price = found
    elif terms.start:
        rate = handling.rate_on(tx, kind, terms.start)
        if rate is None or rate.currency != row["currency"]:
            raise ConflictError("no matching handling rate on the corrected day")
        price = handling.Price(rate.currency, ((units, rate.cents_per_unit),))
    else:
        price = handling.Price(row["currency"], ((units, row["cents_per_unit"]),))
    tx.execute(
        """UPDATE handling_charge SET quantity_milli=?, cents_per_unit=?,amount_cents=?,
            rate_parts=?,updated_at=? WHERE id=?""",
        (units, price.parts[0][1], price.amount.cents, price.encoded(), stamp, charge),
    )
    return Money(row["amount_cents"]), price.amount


def _post(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    invoice: invoicing.Invoice,
    delta: Money,
    reason: str,
) -> None:
    if delta.cents < 0:
        credit_notes.record_credit(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            number=invoice.number,
            amount=Money(-delta.cents),
            reason=reason,
            includes_tax=False,
            separate=True,
        )
    elif delta.cents > 0:
        current = balance.service(tx, invoice)
        tax = (current.net + delta).scaled(
            invoice.tax_basis_points, 10000, rounding=Rounding.HALF_UP
        ) - current.tax
        actions.record(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            invoice=invoice,
            kind="debit",
            amount=delta + tax,
            tax=tax,
            reason=reason,
            stamp=to_text(clock.now()),
        )


def correct(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    charge: str,
    requested: Terms,
    reason: str,
    received_lot: bool = False,
    refresh: bool = False,
) -> Revision:
    if not reason.strip():
        raise ConflictError("a correction needs a reason")
    if requested == Terms() and not refresh:
        raise ConflictError("give the corrected quantity, start, free days, discount or minimum")
    requested.validate(local_date(clock, offset_hours=warehouse.offset_hours(tx)))
    stamp = to_text(clock.now())
    lines = _group(tx, charge)
    if lines:
        if requested.quantity is not None:
            _check_constant(tx, lines[0], charge, requested.quantity, reason)
        before = billing.total_of(lines)
        after = _storage(tx, lines, requested, stamp)
        deltas = {
            line.id: billing.require_charge(tx, line.id).amount - line.amount for line in lines
        }
    else:
        before, after = _handling(tx, charge, requested, stamp, received_lot=received_lot)
        deltas = {charge: after - before}
    # A missing tariff can leave spans of the same usage on different bills.
    # Combine changes once per bill so each gets its own correct tax rounding.
    bills: dict[str, Money] = {}
    number = None
    for source, delta in deltas.items():
        bill = tx.query_one(
            """SELECT i.number FROM invoice_line l JOIN invoice i ON i.id=l.invoice_id
              WHERE l.source_id=? AND i.voided_at IS NULL""",
            (source,),
        )
        if bill:
            code = str(bill["number"])
            if source == charge:
                number = code
            bills[code] = bills.get(code, Money(0)) + delta
    for code, delta in bills.items():
        _post(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            invoice=invoicing.require_by_number(tx, code),
            delta=delta,
            reason=reason,
        )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="correct",
        entity="charge",
        entity_id=charge,
        detail={
            "reason": reason,
            "before": before.format(),
            "after": after.format(),
            "invoice": number,
        },
    )
    return Revision(charge, before, after, number)


def received(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, lot_id: str, day: date
) -> list[Revision]:
    """Update the billing date without moving the physical stock ledger."""
    stamp = to_text(day_start(day, offset_hours=warehouse.offset_hours(tx)))
    tx.execute(
        "INSERT INTO lot_start VALUES (?,?) ON CONFLICT(lot_id) DO UPDATE SET "
        "arrived_at=excluded.arrived_at",
        (lot_id, stamp),
    )
    # An arrival can change the initial placement. A shelf that received a
    # transfer later must keep the transfer date or both shelves earn rent.
    rows = tx.query_all(
        """
        SELECT MIN(s.id) AS id FROM storage_charge s WHERE s.lot_id=?
        AND (SELECT m.reference_type FROM owned_move m
             WHERE m.location_id=s.location_id AND m.item_id=s.item_id
               AND m.lot_id=s.lot_id AND m.owner_id IS s.owner_id AND m.quantity_milli>0
             ORDER BY m.occurred_at,m.id LIMIT 1)='putaway'
        GROUP BY period_start,period_end,location_id,item_id,owner_id,receipt_id
        UNION ALL SELECT DISTINCT h.id FROM handling_charge h JOIN stock_move m
        ON h.document_kind='receipt' AND m.reference_type='receipt'
        AND m.reference_id=h.reference_id
        WHERE m.lot_id=?""",
        (lot_id, lot_id),
    )
    return [
        correct(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            charge=row["id"],
            requested=Terms(start=day),
            received_lot=True,
            reason=f"arrival corrected to {day}",
        )
        for row in rows
    ]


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
) -> tuple[tiers.RateTier, list[Revision]]:
    """Save a tariff block and reprice its unbilled stock in the same transaction."""
    tier = billing.set_tier(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        kind=kind,
        effective_from=effective_from,
        up_to=up_to,
        cents_per_unit_day=cents_per_unit_day,
    )
    billed = invoicing.billed_source_ids(tx, source="storage")
    changes = [
        correct(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            charge=row["id"],
            requested=Terms(),
            refresh=True,
            reason=f"tariff tier {tier.id}",
        )
        for row in tx.query_all(
            "SELECT id FROM storage_charge WHERE rate_id=? ORDER BY id", (tier.rate_id,)
        )
        if row["id"] not in billed
    ]
    return tier, changes
