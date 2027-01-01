"""Trace a posted receipt through the unassigned part of the stock ledger."""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import date

from baywright.clock import Clock, day_start, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import PartnerRole, ReceiptStatus
from baywright.store import audit, billing, invoicing, partners, receiving, warehouse


def _trace(tx: Transaction, receipt: str, owner: str, stamp: str) -> list[str]:
    """Follow split transfers FIFO within each unassigned item, lot and place."""
    rows = tx.query_all(
        """
        SELECT u.*,i.sku,l.code FROM owned_move u JOIN stock_move m ON m.id=u.id
        JOIN item i ON i.id=u.item_id LEFT JOIN lot l ON l.id=u.lot_id
        WHERE u.owner_id IS NULL AND EXISTS(
            SELECT 1 FROM stock_move r WHERE r.reference_type='receipt' AND r.reference_id=?
              AND r.item_id=u.item_id AND r.lot_id IS u.lot_id)
        ORDER BY u.occurred_at,m.rowid
    """,
        (receipt,),
    )
    queues: dict[tuple[str, str | None, str | None], deque[tuple[bool, int]]] = defaultdict(deque)
    transit: list[tuple[bool, int]] = []
    departed = []
    for row in rows:
        queue = queues[row["item_id"], row["lot_id"], row["location_id"]]
        qty = row["quantity_milli"]
        transfer = row["reference_type"] in ("transfer", "putaway")
        parts: list[tuple[bool, int]]
        if qty > 0:
            parts = (
                transit
                if transfer
                else [(row["reference_type"] == "receipt" and row["reference_id"] == receipt, qty)]
            )
            queue.extend(parts)
            transit = []
        else:
            needed = -qty
            parts = []
            while needed and queue:
                ours, available = queue.popleft()
                take = min(needed, available)
                parts.append((ours, take))
                needed -= take
                if take < available:
                    queue.appendleft((ours, available - take))
            if transfer:
                transit = parts
        units = sum(amount for ours, amount in parts if ours)
        if not units:
            continue
        tx.execute(
            "INSERT INTO move_assignment VALUES(?,?,?,?,?)",
            (row["id"], receipt, owner, units if qty > 0 else -units, stamp),
        )
        if qty < 0 and not transfer:
            departed.append(
                f"{Quantity(units).format()} {row['sku']} {row['code'] or ''} "
                f"left unassigned ({row['reference_type']} {row['reference_id']})"
            )
    return departed


def _assign_charges(tx: Transaction, ids: IdFactory, receipt: str, owner: str, stamp: str) -> None:
    """Allocate the stored cents, preserving any earlier discounts and all live bills."""
    offset = warehouse.offset_hours(tx)
    billed = invoicing.billed_source_ids(tx, source="storage")
    periods: dict[tuple[date, date], dict[billing.HeldKey, int]] = {}

    def quantities(start: date, end: date) -> dict[billing.HeldKey, int]:
        if (start, end) not in periods:
            left = day_start(start, offset_hours=offset)
            right = day_start(end, offset_hours=offset)
            owned = billing.quantity_days(tx, start=left, end=right, receipt_id=receipt)
            other = billing.quantity_days(tx, start=left, end=right)
            periods[start, end] = {
                **owned,
                **{key: q for key, q in other.items() if key[3] is None},
            }
        return periods[start, end]

    for line in billing.charges(tx):
        if line.owner_id or line.id in billed:
            continue
        start, end = line.segment_start or line.period_start, line.segment_end or line.period_end
        key = line.location_id, line.item_id, line.lot_id
        whole = quantities(line.period_start, line.period_end)
        if whole.get((*key, owner), 0) <= 0:
            continue
        usage = quantities(start, end)
        units = usage.get((*key, owner), 0)
        remaining = usage.get((*key, None), 0)
        # A zero span kept for a later start correction belongs with its period.
        if not units and not remaining and whole.get((*key, None), 0) > 0:
            continue
        if remaining <= 0:
            tx.execute(
                "UPDATE storage_charge SET owner_id=?,receipt_id=?,updated_at=? WHERE id=?",
                (owner, receipt, stamp, line.id),
            )
        elif units > 0:
            total = units + remaining
            share = (line.amount.cents * units + total // 2) // total
            days = (line.quantity_days_milli * units + total // 2) // total
            tx.execute(
                """INSERT INTO storage_charge
                SELECT ?,period_start,period_end,days,location_id,item_id,lot_id,?,
                       cents_per_unit_day,currency,?,?,?,?,segment_start,segment_end,rate_id,?
                FROM storage_charge WHERE id=?""",
                (
                    ids.new(billing.CHARGE_PREFIX),
                    days,
                    share,
                    stamp,
                    stamp,
                    owner,
                    receipt,
                    line.id,
                ),
            )
            tx.execute(
                """UPDATE storage_charge SET quantity_days_milli=quantity_days_milli-?,
                     amount_cents=amount_cents-?,updated_at=? WHERE id=?""",
                (days, share, stamp, line.id),
            )


def assign(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, number: str, customer: str
) -> tuple[receiving.Receipt, list[str]]:
    receipt = receiving.require_by_number(tx, number)
    if receipt.status != ReceiptStatus.POSTED or receipt.customer_id is not None:
        raise ConflictError("only a posted receipt without a customer can be assigned")
    owner = partners.require_by_code(tx, customer)
    partners.require_role(
        tx, partner_id=owner.id, role=PartnerRole.CUSTOMER, purpose="stock ownership"
    )
    stamp = to_text(clock.now())
    departed = _trace(tx, receipt.id, owner.id, stamp)
    tx.execute(
        "UPDATE receipt SET customer_id=?,updated_at=? WHERE id=?", (owner.id, stamp, receipt.id)
    )
    _assign_charges(tx, ids, receipt.id, owner.id, stamp)
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="assign",
        entity="receipt",
        entity_id=receipt.id,
        detail={"number": number, "customer": customer, "departed": departed},
    )
    return receiving.require(tx, receipt.id), departed
