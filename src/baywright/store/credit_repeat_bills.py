"""Bills that needed more than one credit note, and what they have cost so far.

One credit on a bill is a correction; three on the same bill is a bill that was wrong in three ways
or a customer being bought off one note at a time. The credit notes carry the bill they came off, so
the bills with more than one are a group-by over rows already on the record, and they are the bills
worth looking at before the next one is issued.

A bill that has been voided is not on the list: it was billed and unsaid, so the notes against it
are part of the same withdrawal and not a repeated correction.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import credit_notes, invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class RepeatCredit:
    """One bill credited more than once: who it belongs to, how many notes, and what they cost."""

    customer: str
    bill: str
    notes: int
    credited: Money


def bills(tx: Transaction) -> list[RepeatCredit]:
    """Every live bill with more than one credit note, the most notes first."""
    owners: dict[str, tuple[str, str]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        owners[invoice.id] = (customer, invoice.number)
    running: dict[str, list[int]] = {}
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        if credit.invoice_id not in owners:
            continue
        row = running.setdefault(credit.invoice_id, [0, 0])
        row[0] += 1
        row[1] += credit.amount.cents
    found = [
        RepeatCredit(
            customer=owners[invoice_id][0],
            bill=owners[invoice_id][1],
            notes=counts[0],
            credited=Money(counts[1]),
        )
        for invoice_id, counts in running.items()
        if counts[0] > 1
    ]
    return sorted(found, key=lambda row: (-row.notes, -row.credited.cents, row.bill))


def money(tx: Transaction) -> Money:
    """What the bills credited more than once have cost together."""
    return Money(sum(row.credited.cents for row in bills(tx)))
