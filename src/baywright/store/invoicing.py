"""Invoices: the bill a customer is sent, built from the charges already stored.

An invoice never invents a number. It collects the storage charges and the
handling charges for one period, sums them, and keeps one line per charge it
included, so a question about any figure on the bill is answered by the charge it
came from.

A period is invoiced once, and an invoice with nothing behind it is refused: a
bill for zero tells a customer nothing and is impossible to reconcile against the
ledger, so the operator gets a refusal that names the missing step instead.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.quantity import Quantity
from baywright.store import audit, balance, support

INVOICE_PREFIX: Final[str] = "inv"
LINE_PREFIX: Final[str] = "ivl"


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    """One charge included on the bill."""

    id: str
    source: str
    source_id: str
    amount: Money


@dataclass(frozen=True, slots=True)
class Invoice:
    """One numbered bill for one period."""

    id: str
    number: str
    period_start: date
    period_end: date
    currency: str
    subtotal: Money
    tax: Money
    total: Money
    tax_basis_points: int
    issued_at: str
    line_count: int = 0
    lines: tuple[InvoiceLine, ...] = ()
    voided_at: str | None = None
    void_reason: str | None = None
    customer_id: str | None = None
    customer_code: str | None = None
    disputed_at: str | None = None
    dispute_reason: str | None = None
    due_on: str | None = None

    @property
    def days(self) -> int:
        """The days it charges. The end day belongs to the next period."""
        return (self.period_end - self.period_start).days


def _to_invoice(row: sqlite3.Row, lines: tuple[InvoiceLine, ...] = ()) -> Invoice:
    return Invoice(
        id=str(row["id"]),
        number=str(row["number"]),
        period_start=date.fromisoformat(str(row["period_start"])),
        period_end=date.fromisoformat(str(row["period_end"])),
        currency=str(row["currency"]),
        subtotal=Money(int(row["subtotal_cents"])),
        tax=Money(int(row["tax_cents"])),
        total=Money(int(row["total_cents"])),
        tax_basis_points=int(row["tax_basis_points"]),
        issued_at=str(row["issued_at"]),
        line_count=_line_count_of(row, lines),
        lines=lines,
        voided_at=_optional(row, "voided_at"),
        void_reason=_optional(row, "void_reason"),
        customer_id=_optional(row, "customer_id"),
        customer_code=_optional(row, "customer_code"),
        disputed_at=_optional(row, "disputed_at"),
        dispute_reason=_optional(row, "dispute_reason"),
        due_on=_optional(row, "due_on"),
    )


def _optional(row: sqlite3.Row, column: str) -> str | None:
    """A column that may not be in this query's select list, read as absent."""
    keys = row.keys()
    return support.text_or_none(row[column]) if column in keys else None


def _line_count_of(row: sqlite3.Row, lines: tuple[InvoiceLine, ...]) -> int:
    """How many charges the bill has: counted by the query, or the lines in hand."""
    if lines:
        return len(lines)
    columns = row.keys()
    return int(row["line_count"]) if "line_count" in columns else 0


def _lines_of(tx: Transaction, invoice_id: str) -> tuple[InvoiceLine, ...]:
    rows = tx.query_all(
        "SELECT * FROM invoice_line WHERE invoice_id = ? ORDER BY source, source_id",
        (invoice_id,),
    )
    return tuple(
        InvoiceLine(
            id=str(row["id"]),
            source=str(row["source"]),
            source_id=str(row["source_id"]),
            amount=Money(int(row["amount_cents"])),
        )
        for row in rows
    )


CUSTOMER_JOIN: Final[str] = (
    "SELECT invoice.*, partner.code AS customer_code FROM invoice "
    "LEFT JOIN partner ON partner.id = invoice.customer_id "
)


def find_by_number(tx: Transaction, number: str) -> Invoice | None:
    """The invoice with this number, or ``None``."""
    row = tx.query_one(f"{CUSTOMER_JOIN}WHERE invoice.number = ?", (number,))
    if row is None:
        return None
    return _to_invoice(row, _lines_of(tx, str(row["id"])))


def require(tx: Transaction, invoice_id: str) -> Invoice:
    """The invoice with this identifier, or a typed not-found error."""
    row = tx.query_one(f"{CUSTOMER_JOIN}WHERE invoice.id = ?", (invoice_id,))
    if row is None:
        raise ConflictError("no invoice has that identifier", invoice_id=invoice_id)
    return _to_invoice(row, _lines_of(tx, invoice_id))


def require_by_number(tx: Transaction, number: str) -> Invoice:
    """The invoice with this number, or a typed not-found error."""
    found = find_by_number(tx, number)
    if found is None:
        raise ConflictError("no invoice has that number", number=number)
    return found


def list_invoices(tx: Transaction, *, limit: int | None = None) -> list[Invoice]:
    """Invoices newest first."""
    support.check_page_size(limit)
    rows = tx.query_page(
        "SELECT i.*, (SELECT COUNT(*) FROM invoice_line line WHERE line.invoice_id = i.id) "
        "AS line_count, partner.code AS customer_code FROM invoice i "
        "LEFT JOIN partner ON partner.id = i.customer_id "
        "ORDER BY i.period_start DESC, i.number LIMIT ?",
        (),
        limit=limit,
    )
    return [_to_invoice(row) for row in rows]


def _void_blockers(tx: Transaction, bill: Invoice, *, replace: bool) -> list[str]:
    """Give the clerk each live entry and the exact action that releases it."""
    blockers = []
    for row in tx.query_all(
        """SELECT a.id,a.kind,i.number AS source,t.number AS destination
        FROM invoice_action a JOIN invoice i ON i.id=a.invoice_id
        LEFT JOIN invoice t ON t.id=a.target_id
        WHERE (a.invoice_id=? OR a.target_id=?) AND a.kind IN ('apply','refund')
        AND NOT EXISTS (SELECT 1 FROM application_cancel c WHERE c.application_id=a.id)
        AND NOT EXISTS (SELECT 1 FROM invoice_action r WHERE r.refund_id=a.id)
        ORDER BY a.occurred_at DESC,a.rowid DESC""",
        (bill.id, bill.id),
    ):
        label = (
            "refund"
            if row["kind"] == "refund"
            else f"application {row['source']} to {row['destination']}"
        )
        blockers.append(f"{label}: invoice cancel {row['id']} --reason REASON")
    blockers.extend(
        f"payment: invoice cancel {row['id']} --reason REASON"
        for row in tx.query_all("SELECT id FROM active_payment WHERE invoice_id=?", (bill.id,))
    )
    for row in tx.query_all(
        """SELECT taxable,SUM(amount_cents-tax_cents) AS net FROM invoice_fee
        WHERE invoice_id=? GROUP BY taxable HAVING SUM(amount_cents)>0""",
        (bill.id,),
    ):
        flag = "--taxed" if row["taxable"] else "--untaxed"
        blockers.append(
            f"fees: invoice uncharge {bill.number} --amount {Money(row['net']).format()} "
            f"{flag} --reason REASON"
        )
    if balance.written_off_of(tx, bill.id).cents:
        blockers.append(f"write-off: invoice write-off {bill.number} --reverse --reason REASON")
    if not replace and (
        balance.credited_of(tx, bill.id).cents
        or tx.query_one(
            "SELECT 1 FROM invoice_action WHERE kind='debit' AND invoice_id=?", (bill.id,)
        )
    ):
        blockers.append(
            f"service corrections: invoice void {bill.number} --replace --reason REASON"
        )
    return blockers


def void(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    reason: str,
    replace: bool = False,
) -> Invoice:
    """Mark an invoice void, keeping it readable and taking it out of the numbers.

    An invoice is never edited, so a bill issued in error is marked rather than
    changed: the customer may already hold a copy, and the number has to keep meaning
    the same bill. An invoice with money against it is refused - voiding it would
    hide a payment or a loss - and the reason is required, because a void row with no
    reason is an invoice that vanished from the books without an explanation.
    """
    invoice = require_by_number(tx, number)
    if invoice.voided_at is not None:
        raise ConflictError("this invoice is already void", number=number)
    if not reason.strip():
        raise ConflictError(
            "a void invoice needs a reason: it is the record of why the bill was wrong",
            number=number,
        )
    blockers = _void_blockers(tx, invoice, replace=replace)
    if blockers:
        raise ConflictError(
            "this invoice has money against it. Clear these entries before reissuing:\n"
            + "\n".join(blockers),
            number=number,
            blockers=blockers,
        )
    moment = to_text(clock.now())
    support.set_column(
        tx,
        table="invoice",
        identifier=invoice.id,
        column="voided_at",
        value=moment,
        updated_at=moment,
    )
    support.set_column(
        tx,
        table="invoice",
        identifier=invoice.id,
        column="void_reason",
        value=reason.strip(),
        updated_at=moment,
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="void",
        entity="invoice",
        entity_id=invoice.id,
        detail={"number": number, "reason": reason.strip(), "total": invoice.total.format()},
    )
    return require_by_number(tx, number)


def require_live(tx: Transaction, number: str, *, purpose: str) -> Invoice:
    """An invoice money may still be recorded against, refusing a void one by name.

    A void invoice is one that was issued in error and taken out of the numbers. Its open
    balance reads zero, so a money path that only checks the balance refuses with "nothing
    is open", which reads like a bill that was paid rather than one that was cancelled. The
    refusal belongs where the reason is known, so every path that records money against a
    bill asks this first.
    """
    invoice = require_by_number(tx, number)
    if invoice.voided_at is not None:
        reason = invoice.void_reason or ""
        raised = (
            f"this invoice is void ({reason}): {purpose}"
            if reason
            else (f"this invoice is void: {purpose}")
        )
        raise ConflictError(raised, number=number, void_reason=reason)
    return invoice


def dispute(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    reason: str,
) -> Invoice:
    """Record that the customer is arguing about this bill, and why.

    Nothing about the balance changes: the money is still owed until somebody agrees
    otherwise, and a dispute is not a credit. What changes is that the debt stops looking
    like a quiet one, so the reminder letter does not go out to a customer who is already
    on the phone. A void bill cannot be disputed, because there is nothing to argue about.
    """
    invoice = require_by_number(tx, number)
    if invoice.voided_at is not None:
        raise ConflictError("this invoice is void: there is nothing to dispute", number=number)
    if invoice.disputed_at is not None:
        raise ConflictError("this invoice is already disputed", number=number)
    if not reason.strip():
        raise ConflictError(
            "a dispute needs a reason: it is the record of what the customer says is wrong",
            number=number,
        )
    moment = to_text(clock.now())
    support.set_column(
        tx,
        table="invoice",
        identifier=invoice.id,
        column="disputed_at",
        value=moment,
        updated_at=moment,
    )
    support.set_column(
        tx,
        table="invoice",
        identifier=invoice.id,
        column="dispute_reason",
        value=reason.strip(),
        updated_at=moment,
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="dispute",
        entity="invoice",
        entity_id=invoice.id,
        detail={"number": number, "reason": reason.strip()},
    )
    return require_by_number(tx, number)


def resolve(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, number: str) -> Invoice:
    """Close a dispute once it is settled, leaving the bill where it was."""
    invoice = require_by_number(tx, number)
    if invoice.disputed_at is None:
        raise ConflictError("this invoice is not disputed", number=number)
    moment = to_text(clock.now())
    support.set_column(
        tx,
        table="invoice",
        identifier=invoice.id,
        column="disputed_at",
        value=None,
        updated_at=moment,
    )
    support.set_column(
        tx,
        table="invoice",
        identifier=invoice.id,
        column="dispute_reason",
        value=None,
        updated_at=moment,
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="resolve",
        entity="invoice",
        entity_id=invoice.id,
        detail={"number": number},
    )
    return require_by_number(tx, number)


@dataclass(frozen=True, slots=True)
class SourceTotal:
    """What one customer, or one billing month, was charged under one kind of charge."""

    bucket: str
    source: str
    amount: Money
    lines: int


_SOURCE_TOTALS_BY_CUSTOMER: Final[str] = (
    "SELECT COALESCE(partner.code, '') AS bucket, line.source AS source, "
    "SUM(line.amount_cents) AS cents, COUNT(*) AS lines FROM invoice_line line "
    "JOIN invoice bill ON bill.id = line.invoice_id "
    "LEFT JOIN partner ON partner.id = bill.customer_id "
    "WHERE bill.voided_at IS NULL AND (? IS NULL OR bill.period_start >= ?) "
    "GROUP BY bucket, line.source ORDER BY bucket, line.source"
)
_SOURCE_TOTALS_BY_MONTH: Final[str] = (
    "SELECT substr(bill.period_start, 1, 7) AS bucket, line.source AS source, "
    "SUM(line.amount_cents) AS cents, COUNT(*) AS lines FROM invoice_line line "
    "JOIN invoice bill ON bill.id = line.invoice_id "
    "WHERE bill.voided_at IS NULL AND (? IS NULL OR bill.period_start >= ?) "
    "GROUP BY bucket, line.source ORDER BY bucket, line.source"
)


def amounts_by_source(
    tx: Transaction, *, since: date | None = None, by_month: bool = False
) -> list[SourceTotal]:
    """The money each bucket was billed under each kind of charge.

    A voided bill is left out: it is not money the customer owes, so its lines are not
    money to divide. A credit note is a document of its own and does not rewrite the line
    it argues with, which is why this reads the bill's own lines rather than adding the
    balance up a second time and hoping the two agree.
    """
    bound = None if since is None else since.isoformat()
    statement = _SOURCE_TOTALS_BY_MONTH if by_month else _SOURCE_TOTALS_BY_CUSTOMER
    rows = tx.query_all(statement, (bound, bound))
    return [
        SourceTotal(
            bucket=str(row["bucket"]),
            source=str(row["source"]),
            amount=Money(int(row["cents"])),
            lines=int(row["lines"]),
        )
        for row in rows
    ]


def billed_source_ids(tx: Transaction, *, source: str | None = None) -> set[str]:
    """The charges that already sit on a live bill, by the line that carries them.

    A charge on a voided bill is not counted as billed: the bill was cancelled, so the
    money it would have collected never left, and the work behind the charge is exactly
    the work nobody has asked the customer to pay for.
    """
    rows = tx.query_all(
        "SELECT line.source_id AS source_id FROM invoice_line line "
        "JOIN invoice bill ON bill.id = line.invoice_id "
        "WHERE bill.voided_at IS NULL AND (? IS NULL OR line.source = ?)",
        (source, source),
    )
    return {str(row["source_id"]) for row in rows}


def line_details(tx: Transaction, line: InvoiceLine) -> dict[str, str]:
    """Describe the current service alongside the amount on the issued line."""
    if line.source == "storage":
        row = tx.query_one(
            """SELECT c.*,i.sku,l.code FROM storage_charge c JOIN item i
            ON i.id=c.item_id JOIN location l ON l.id=c.location_id WHERE c.id=?""",
            (line.source_id,),
        )
        if row is None:
            return {}
        return {
            "item": row["sku"],
            "place": row["code"],
            "days": str(row["days"]),
            "from": row["segment_start"] or row["period_start"],
            "to": row["segment_end"] or row["period_end"],
            "quantity_days": Quantity(row["quantity_days_milli"]).format(),
            "rate": Money(row["cents_per_unit_day"]).format(),
            "current": Money(row["amount_cents"]).format(),
        }
    row = tx.query_one(
        """SELECT h.*,COALESCE(r.number,o.number) AS number,
           GROUP_CONCAT(DISTINCT i.sku) AS items,GROUP_CONCAT(DISTINCT l.code) AS places
           FROM handling_charge h LEFT JOIN receipt r ON r.id=h.reference_id
           LEFT JOIN outbound_order o ON o.id=h.reference_id
           LEFT JOIN stock_move m ON m.reference_id=h.reference_id AND m.kind=h.document_kind
           LEFT JOIN item i ON i.id=m.item_id LEFT JOIN location l ON l.id=m.location_id
           WHERE h.id=? GROUP BY h.id""",
        (line.source_id,),
    )
    if row is None:
        return {}
    rates = json.loads(row["rate_parts"]) or [(row["quantity_milli"], row["cents_per_unit"])]
    return {
        "item": row["items"] or "",
        "place": row["places"] or "dock",
        "document": row["number"] or row["reference_id"],
        "quantity": Quantity(row["quantity_milli"]).format(),
        "rate": ", ".join(f"{Quantity(q).format()} x {Money(rate).format()}" for q, rate in rates),
        "current": Money(row["amount_cents"]).format(),
    }
