"""Cash returned, transferred or reversed. Each action is an immutable ledger entry."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import Clock, day_of, from_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.store import balance, invoicing, support, warehouse
from baywright.store.history import at_close


@dataclass(frozen=True, slots=True)
class Action:
    id: str
    number: str
    kind: str
    amount: Money
    at: str
    reason: str


def record(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    invoice: invoicing.Invoice,
    kind: str,
    amount: Money,
    reason: str,
    stamp: str,
    target_id: str | None = None,
    payment_id: str | None = None,
    refund_id: str | None = None,
    tax: Money | None = None,
) -> Action:
    if not reason.strip():
        raise ConflictError(f"a {kind} needs a reason")
    if amount.cents <= 0:
        raise ConflictError("the amount must be more than zero")
    identifier = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="invoice_action",
        prefix="act",
        values={
            "invoice_id": invoice.id,
            "amount_cents": amount.cents,
            "tax_cents": 0 if tax is None else tax.cents,
            "kind": kind,
            "reason": reason.strip(),
            "occurred_at": stamp,
            "payment_id": payment_id,
            "refund_id": refund_id,
            "target_id": target_id,
        },
        detail={
            "invoice": invoice.number,
            "kind": kind,
            "amount": amount.format(),
            "reason": reason.strip(),
            "target": target_id,
            "payment": payment_id,
            "refund": refund_id,
        },
    )
    return Action(identifier, invoice.number, kind, amount, stamp, reason.strip())


def _check_destination(tx: Transaction, application: str, stamp: str) -> None:
    """Undo downstream payments first, including on a backdated cancellation."""
    rows = tx.query_all(
        """SELECT a.id, t.number AS destination, i.number AS bill, a.kind,
                  COALESCE(c.occurred_at, r.occurred_at) AS undone
           FROM invoice_action original
           JOIN invoice i ON i.id=original.target_id
           JOIN invoice_action a ON a.invoice_id=i.id
           LEFT JOIN invoice t ON t.id=a.target_id
           LEFT JOIN application_cancel c ON c.application_id=a.id
           LEFT JOIN invoice_action r ON r.refund_id=a.id
           WHERE original.id=? AND a.kind IN ('refund','apply')
           AND (a.occurred_at,a.rowid)>(original.occurred_at,original.rowid)
           ORDER BY a.occurred_at DESC,a.rowid DESC""",
        (application,),
    )
    offset = warehouse.offset_hours(tx)
    for row in rows:
        if row["undone"] and day_of(from_text(row["undone"]), offset_hours=offset) <= day_of(
            from_text(stamp), offset_hours=offset
        ):
            continue
        where = "refund" if row["kind"] == "refund" else f"application to {row['destination']}"
        advice = (
            f"cancel on or after {day_of(from_text(row['undone']), offset_hours=offset)}"
            if row["undone"]
            else f"first run invoice cancel {row['id']} --reason REASON"
        )
        raise ConflictError(f"{row['bill']} used this money for {where} {row['id']}. {advice}")


def cancel(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    entry: str,
    reason: str,
    on: date | None = None,
) -> Action:
    row = tx.query_one(
        """
        SELECT i.number,p.amount_cents,p.paid_at AS stamp,'payment' AS kind
        FROM invoice_payment p JOIN invoice i ON i.id=p.invoice_id WHERE p.id=?
        UNION ALL
        SELECT i.number,a.amount_cents,a.occurred_at,a.kind
        FROM invoice_action a JOIN invoice i ON i.id=a.invoice_id
        WHERE a.id=? AND a.kind IN ('refund','apply')""",
        (entry, entry),
    )
    if row is None:
        raise ConflictError("no payment, refund or application has that ID", entry=entry)
    if tx.query_one(
        "SELECT id FROM invoice_action WHERE payment_id=? OR refund_id=? "
        "UNION ALL SELECT id FROM application_cancel WHERE application_id=?",
        (entry, entry, entry),
    ):
        raise ConflictError("this entry is already cancelled", entry=entry)
    offset = warehouse.offset_hours(tx)
    stamp = support.stamp_on(clock, on, field="cancelled-on", offset_hours=offset)
    if day_of(from_text(stamp), offset_hours=offset) < day_of(
        from_text(row["stamp"]), offset_hours=offset
    ):
        raise ConflictError("a cancellation cannot come before the entry it cancels")
    invoice = invoicing.require_live(tx, row["number"], purpose="cannot cancel an entry")
    if row["kind"] == "apply":
        if not reason.strip():
            raise ConflictError("a cancellation needs a reason")
        stamp = max(stamp, str(row["stamp"]))
        _check_destination(tx, entry, stamp)
        identifier = support.audited_insert(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            table="application_cancel",
            prefix="act",
            values={"application_id": entry, "occurred_at": stamp, "reason": reason.strip()},
            detail={"application": entry, "invoice": invoice.number, "reason": reason.strip()},
        )
        return Action(
            identifier,
            invoice.number,
            "cancel-apply",
            Money(row["amount_cents"]),
            stamp,
            reason.strip(),
        )
    payment = row["kind"] == "payment"
    return record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        invoice=invoice,
        kind="cancel-" + str(row["kind"]),
        amount=Money(int(row["amount_cents"])),
        reason=reason,
        stamp=max(stamp, str(row["stamp"])),
        payment_id=entry if payment else None,
        refund_id=None if payment else entry,
    )


def check_repeat(
    tx: Transaction,
    *,
    kind: str,
    invoice: invoicing.Invoice,
    amount: Money,
    reason: str,
    stamp: str,
) -> None:
    """Compare the entered amount and warehouse day, ignoring cancelled refunds."""
    rows = tx.query_all(
        """
        SELECT credited_at AS stamp FROM invoice_credit
        WHERE ?='credit' AND invoice_id=? AND reason=?
          AND amount_cents-CASE WHEN includes_tax THEN 0 ELSE tax_cents END=?
        UNION ALL
        SELECT a.occurred_at FROM invoice_action a
        WHERE ?1='refund' AND a.invoice_id=?2 AND a.reason=?3 AND a.amount_cents=?4
          AND a.kind='refund' AND NOT EXISTS (SELECT 1 FROM invoice_action r WHERE r.refund_id=a.id)
    """,
        (kind, invoice.id, reason.strip(), amount.cents),
    )
    offset = warehouse.offset_hours(tx)
    day = day_of(from_text(stamp), offset_hours=offset)
    if any(day_of(from_text(r["stamp"]), offset_hours=offset) == day for r in rows):
        raise ConflictError(
            f"this {kind} is already recorded on {day} for {invoice.number}",
            hint=f"use --separate for a separate {kind}",
        )


def spend(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    amount: Money,
    reason: str,
    on: date | None = None,
    target: str | None = None,
    separate: bool = False,
) -> Action:
    source = invoicing.require_live(tx, number, purpose="no money is held")
    offset = warehouse.offset_hours(tx)
    stamp = support.stamp_on(clock, on, field="on", offset_hours=offset)
    if target is None and not separate:
        check_repeat(tx, kind="refund", invoice=source, amount=amount, reason=reason, stamp=stamp)
    available = balance.held_of(tx, source.id)
    if on is not None:
        with at_close(tx, on):
            earlier = (
                balance.held_of(tx, source.id) if invoicing.find_by_number(tx, number) else Money(0)
            )
        available = Money(min(available.cents, earlier.cents))
    if amount.cents > available.cents:
        raise ConflictError(f"only {available.format()} is held on {number}")
    destination = None
    if target is not None:
        other = invoicing.require_live(tx, target, purpose="cannot apply money here")
        if (
            other.customer_id != source.customer_id
            or not source.customer_id
            or other.currency != source.currency
        ):
            raise ConflictError("both bills must have the same customer and currency")
        if amount.cents > balance.outstanding_of(tx, other.id).cents:
            raise ConflictError("that exceeds the target invoice balance")
        destination = other.id
    return record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        invoice=source,
        kind="refund" if target is None else "apply",
        amount=amount,
        reason=reason,
        stamp=stamp,
        target_id=destination,
    )
