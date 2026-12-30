"""
Payments recorded twice: the same reference, the same amount, the same bill.

A payment entered twice is the commonest way a customer ends up in credit without asking for it.
The two rows are identical in everything but their id, so a group over the bill, the reference
and the amount finds them, and the second row of each group is money that was counted twice.

A payment with no reference is not matched here, because two payments with nothing to tell them
apart may genuinely be two payments. Only a repeated reference on the same bill for the same
amount is listed, which is the shape a double entry takes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import payments

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class DuplicatePayment:
    """One repeated payment: the bill, the reference, and how many times it was recorded."""

    bill: str
    reference: str
    amount: Money
    times: int

    @property
    def excess(self) -> Money:
        """The money counted more than once."""
        return Money(self.amount.cents * (self.times - 1))


def payments_twice(tx: Transaction) -> list[DuplicatePayment]:
    """Every payment recorded more than once, the one counted most times first."""
    running: dict[tuple[str, str, int], int] = {}
    for payment in payments.payments(tx, limit=MAX_ROWS):
        reference = (payment.reference or "").strip()
        if not reference:
            continue
        key = (payment.invoice_number, reference, payment.amount.cents)
        running[key] = running.get(key, 0) + 1
    found = [
        DuplicatePayment(bill=bill, reference=reference, amount=Money(cents), times=times)
        for (bill, reference, cents), times in running.items()
        if times > 1
    ]
    return sorted(found, key=lambda row: (-row.times, -row.amount.cents, row.bill))


def money(tx: Transaction) -> Money:
    """What all the repeated payments counted twice come to together."""
    return Money(sum(row.excess.cents for row in payments_twice(tx)))
