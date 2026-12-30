"""What each customer's payment terms are worth, in money still owed.

Terms are a number of days recorded on a partner and nothing else: the page that lists them
says who has thirty days and who has none, and the page that lists what is owed says how much
is open. Neither says what the terms cost, and the two questions are the same question - the
longer the terms, the more money is outstanding at any moment, and a customer given sixty days
is a customer the warehouse is financing.

So this puts each customer's terms next to what they still owe, and the open money on terms
longer than the warehouse's own stated default. A customer with no terms recorded is on the
page too: an unrecorded term is not a short one, it is one nobody wrote down, and it is the
one worth a look before the next bill goes out on it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.spec.enums import PartnerRole
from baywright.store import balance, invoicing, partners

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CustomerTerms:
    """One customer's terms and the money riding on them."""

    customer: str
    name: str
    days: int | None
    invoices: int
    open: Money

    @property
    def recorded(self) -> bool:
        """Whether a term was written down at all."""
        return self.days is not None


def open_by_customer(tx: Transaction) -> dict[str, list[int]]:
    """Each customer's open bills and the money still owed on them, by partner code."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        code = invoice.customer_code or ""
        row = running.setdefault(code, [0, 0])
        row[0] += 1
        row[1] += max(0, invoice.total.cents - _settled(tx, invoice.id))
    return running


def _settled(tx: Transaction, invoice_id: str) -> int:
    """What has come off a bill already: paid, credited, written off, less fees added."""
    paid = balance.paid_of(tx, invoice_id).cents
    credited = balance.credited_of(tx, invoice_id).cents
    given_up = balance.written_off_of(tx, invoice_id).cents
    added = balance.fees_of(tx, invoice_id).cents
    return paid + credited + given_up - added


def by_customer(tx: Transaction) -> list[CustomerTerms]:
    """Every customer with an open bill, the longest terms first."""
    owed = open_by_customer(tx)
    found: list[CustomerTerms] = []
    for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER, limit=MAX_ROWS):
        counts = owed.get(partner.code)
        if counts is None or counts[1] <= 0:
            continue
        found.append(
            CustomerTerms(
                customer=partner.code,
                name=partner.name,
                days=partner.payment_terms_days,
                invoices=counts[0],
                open=Money(counts[1]),
            )
        )
    return sorted(found, key=lambda row: (-(row.days or -1), -row.open.cents, row.customer))


def share_above(tx: Transaction, *, days: int) -> int:
    """The part of the open money that sits on terms longer than this, in basis points."""
    found = by_customer(tx)
    whole = sum_money([row.open for row in found])
    if whole.cents == 0:
        return 0
    long_dated = sum_money([row.open for row in found if (row.days or 0) > days])
    return (
        Money(long_dated.cents)
        .scaled(numerator=BASIS_POINTS, denominator=whole.cents, rounding=Rounding.HALF_UP)
        .cents
    )
