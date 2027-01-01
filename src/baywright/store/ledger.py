"""One invoice as a ledger: every movement of its balance, in order, with a running total.

A customer's question is never "what is the total" - it is "why did this change". The
statement answers it by listing the invoice, then every payment, credit note and
write-off against it in the order they happened, each with the balance after it, so the
answer is a line rather than an explanation.

The rows are read from the same tables the balance is computed from, and the last
balance on the statement is the balance a payment is refused against. A statement that
added up its own way would be a second opinion about the same money, and the second
opinion is the one a customer would quote back.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.money import Money
from baywright.store import balance, invoicing, partners, warehouse
from baywright.store.history import at_close

ISSUED: Final[str] = "invoice"
PAID: Final[str] = "payment"
CREDITED: Final[str] = "credit"
WRITTEN_OFF: Final[str] = "write-off"
CHARGED: Final[str] = "charge"
VOIDED: Final[str] = "void"
# A statement reads the whole account, so the invoice list it starts from is the
# longest page the store allows rather than the default one.

# The three tables that take money off an invoice, each with its own day and its own
# word for why. They are listed once, here, so a fourth one cannot be forgotten.
REDUCTIONS: Final[tuple[tuple[str, str, str], ...]] = (
    (PAID, "invoice_payment", "paid_at"),
    (CREDITED, "invoice_credit", "credited_at"),
    (WRITTEN_OFF, "writeoff_entry", "written_off_at"),
)


@dataclass(frozen=True, slots=True)
class Entry:
    """One movement of an invoice's balance, and what the balance was after it."""

    kind: str
    at: datetime
    detail: str
    amount: Money
    balance_after: Money


def _reductions(tx: Transaction, invoice_id: str) -> list[tuple[datetime, int, str, str, int]]:
    """Every payment, credit and write-off against one invoice, with its day."""
    found: list[tuple[datetime, int, str, str, int]] = []
    for order, (kind, table, stamp) in enumerate(REDUCTIONS, start=1):
        detail_column = "reference" if table == "invoice_payment" else "reason"
        rows = tx.query_all(
            f"SELECT amount_cents, {stamp} AS at, "  # noqa: S608 - table and columns are ours
            f"{detail_column} AS detail FROM {table} WHERE invoice_id = ?",
            (invoice_id,),
        )
        found += [
            (
                from_text(str(row["at"])),
                0 if row["amount_cents"] < 0 else order,
                "reverse-write-off" if row["amount_cents"] < 0 else kind,
                str(row["detail"] or ""),
                int(row["amount_cents"]),
            )
            for row in rows
        ]
    return found


def _fee_time(tx: Transaction, stamp: str, charged_on: str) -> datetime:
    moment = from_text(stamp)
    day = date.fromisoformat(charged_on)
    return moment + (day - day_of(moment, offset_hours=warehouse.offset_hours(tx)))


def _additions(tx: Transaction, invoice_id: str) -> list[tuple[datetime, int, str, str, int]]:
    """Every charge added after issue against one invoice, with its day."""
    found = [
        (
            _fee_time(tx, str(row["created_at"]), str(row["charged_on"])),
            len(REDUCTIONS) + 1,
            CHARGED,
            str(row["reason"] or ""),
            int(row["amount_cents"]),
        )
        for row in tx.query_all("SELECT * FROM invoice_fee WHERE invoice_id=?", (invoice_id,))
    ]
    found.extend(
        (
            from_text(row["occurred_at"]),
            5,
            str(row["kind"]),
            f"{row['id']} {row['reason']}",
            int(row["cents"]),
        )
        for row in tx.query_all("SELECT * FROM action_entry WHERE invoice_id=?", (invoice_id,))
    )
    return found


def statement(tx: Transaction, *, number: str) -> list[Entry]:
    """The invoice and everything that moved its balance, oldest first."""
    invoice = invoicing.require_by_number(tx, number)
    if invoice.voided_at is not None:
        # A void bill was issued in error: the statement is the void and nothing else,
        # because every figure on it stopped being owed on that day.
        return [
            Entry(
                kind=VOIDED,
                at=from_text(invoice.voided_at),
                detail=invoice.void_reason or "",
                amount=invoice.total,
                balance_after=Money(0),
            )
        ]
    movements: list[tuple[datetime, int, str, str, int]] = [
        (from_text(invoice.issued_at), 0, ISSUED, invoice.customer_code or "", invoice.total.cents)
    ]
    for at, order, kind, detail, cents in _reductions(tx, invoice.id):
        movements.append((at, order, kind, detail, -cents))
    for at, order, kind, detail, cents in _additions(tx, invoice.id):
        movements.append((at, order, kind, detail, cents))
    movements.sort(key=lambda movement: (movement[0], movement[1]))
    running = 0
    entries: list[Entry] = []
    for at, _order, kind, detail, cents in movements:
        running += cents
        entries.append(
            Entry(
                kind=kind,
                at=at,
                detail=detail,
                amount=Money(abs(cents)),
                balance_after=Money(running),
            )
        )
    return entries


@dataclass(frozen=True, slots=True)
class CustomerStatement:
    """One customer's account: every invoice and every movement, in order."""

    customer: str
    currency: str
    entries: list[Entry]
    invoiced: Money
    outstanding: Money
    opening: Money = Money(0)
    closing: Money = Money(0)
    held_money: Money = Money(0)


def customer_statement(
    tx: Transaction,
    *,
    customer: str,
    since: date | None = None,
    until: date | None = None,
) -> CustomerStatement:
    """Every invoice for one customer with its movements, oldest first.

    The running balance is the customer's, not one invoice's: a payment arrives against
    a bill, but the question a customer asks is about the account, and a page that
    started each invoice from zero would make them add up four numbers by hand. A void
    invoice is left out - it was issued in error and was never owed - so the total on
    the page is a total of real bills.
    """
    found = partners.find_by_code(tx, customer)
    if found is None:
        raise ConflictError("no partner has that code", customer=customer)
    if until is not None and tx.report_day is None:
        with at_close(tx, until - timedelta(days=1)):
            return customer_statement(tx, customer=customer, since=since, until=until)
    invoices = [
        invoice
        for invoice in invoicing.list_invoices(tx)
        if invoice.customer_code == found.code and invoice.voided_at is None
    ]
    movements: list[tuple[datetime, int, str, str, int]] = []
    invoiced = 0
    currency = ""
    for index, invoice in enumerate(invoices):
        currency = currency or invoice.currency
        invoiced += invoice.total.cents
        movements.append(
            (
                from_text(invoice.issued_at),
                index * 10,
                f"{ISSUED} {invoice.number}",
                invoice.period_start.isoformat(),
                invoice.total.cents,
            )
        )
        for at, order, kind, detail, cents in _reductions(tx, invoice.id):
            movements.append((at, index * 10 + order, f"{kind} {invoice.number}", detail, -cents))
        for at, order, kind, detail, cents in _additions(tx, invoice.id):
            movements.append((at, index * 10 + order, f"{kind} {invoice.number}", detail, cents))
    movements.sort(key=lambda movement: (movement[0], movement[1]))
    offset = warehouse.offset_hours(tx)
    running = 0
    opening = 0
    closing = 0
    entries: list[Entry] = []
    for at, _order, kind, detail, cents in movements:
        running += cents
        moved_on = day_of(at, offset_hours=offset)
        if since is not None and moved_on < since:
            opening = running
            continue
        if until is not None and moved_on >= until:
            continue
        closing = running
        entries.append(
            Entry(
                kind=kind,
                at=at,
                detail=detail,
                amount=Money(abs(cents)),
                balance_after=Money(running),
            )
        )
    if not entries:
        closing = opening
    held = Money(sum(balance.held_of(tx, i.id).cents for i in invoices))
    return CustomerStatement(
        customer=found.code,
        currency=currency,
        entries=entries,
        invoiced=Money(invoiced),
        outstanding=Money(running) + held,
        opening=Money(opening),
        closing=Money(closing),
        held_money=held,
    )
