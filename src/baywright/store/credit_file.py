"""One customer's credit file: everything the person on the phone needs, on one page.

The reports each answer one question about a customer, and answering four of them while the
customer waits is how somebody reads the wrong line aloud. This gathers the same facts -
the limit, what is open against it, the promises, the disputes, the last money in and the
bills themselves - into one document with one date on it, so the answer to "where do we
stand?" is a page rather than a hunt.

Nothing here is computed twice: every figure comes from the module that owns it, so the file
cannot disagree with the report it came from.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import ar, disputes, exposure, partners, payments, promises, warehouse
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class CreditFile:
    """A customer's standing as of one day, ready to print or save."""

    as_of: date
    customer: str
    name: str
    limit: Money | None
    open: Money
    headroom: Money | None
    over: Money
    terms_days: int | None
    held_since: date | None
    hold_reason: str | None
    review_on: date | None
    promises_kept: int
    promises_broken: int
    promises_standing: int
    disputes_open: int
    disputes_money: Money
    last_payment: date | None
    bills: list[ar.OpenBill]
    held_money: Money = Money(0)

    @property
    def held(self) -> bool:
        """Whether somebody has stopped this customer's orders."""
        return self.held_since is not None


@historical
def build(tx: Transaction, *, as_of: date, customer: str, limit: int | None = None) -> CreditFile:
    """Read one customer's credit file, refusing a code nobody has."""
    partner = partners.require_by_code(tx, customer)
    hold = exposure.hold_for(tx, customer=partner.code)
    record = promises.record_of(tx, as_of=as_of, customer=partner.code)
    argued = disputes.disputes(tx, as_of=as_of, customer=partner.code)
    book = ar.one_customer(tx, as_of=as_of, customer=partner.code)
    bills = [bill for bill in ar.open_bills(tx, as_of=as_of) if bill.customer == partner.code]
    return CreditFile(
        as_of=as_of,
        customer=partner.code,
        name=partner.name,
        limit=partner.credit_limit,
        open=hold.open,
        headroom=hold.headroom,
        over=hold.over,
        terms_days=partner.payment_terms_days,
        held_since=None
        if partner.credit_hold_at is None
        else warehouse.calendar_day(tx, partner.credit_hold_at),
        hold_reason=partner.credit_hold_reason,
        review_on=partner.credit_hold_review_on,
        promises_kept=0 if record is None else record.kept,
        promises_broken=0 if record is None else record.broken,
        promises_standing=0 if record is None else record.standing,
        disputes_open=len(argued),
        disputes_money=Money(sum(entry.open.cents for entry in argued)),
        last_payment=payments.last_for_customer(tx, customer=partner.code),
        bills=bills[:limit],
        held_money=Money(0) if book is None else book.held_money,
    )


def lines(found: CreditFile) -> list[str]:
    """The file as plain lines, so a terminal and a saved document say the same thing."""
    written = [
        f"CREDIT FILE  {found.customer}  {found.name}",
        f"as of {found.as_of.isoformat()}",
        "",
        f"limit      {'none' if found.limit is None else found.limit.format()}",
        f"open       {found.open.format()}",
        f"headroom   {'unlimited' if found.headroom is None else found.headroom.format()}",
        f"over       {found.over.format()}",
        f"terms      {'none' if found.terms_days is None else str(found.terms_days) + ' days'}",
    ]
    if found.held_money.cents:
        written.append(f"held money {found.held_money.format()}")
    if found.held:
        since = "" if found.held_since is None else found.held_since.isoformat()
        written.append(f"hold       since {since}: {found.hold_reason or 'no reason recorded'}")
        if found.review_on is not None:
            written.append(f"review     {found.review_on.isoformat()}")
    else:
        written.append("hold       none")
    written.extend(
        [
            (
                f"promises   {found.promises_kept} kept, {found.promises_broken} broken, "
                f"{found.promises_standing} standing"
            ),
            f"disputes   {found.disputes_open} open, {found.disputes_money.format()}",
            "paid       "
            + ("never" if found.last_payment is None else found.last_payment.isoformat()),
        ]
    )
    if not found.bills:
        written.append("bills      none open")
        return written
    written.append("bills")
    for bill in found.bills:
        due = "no due date" if bill.due_on is None else f"due {bill.due_on.isoformat()}"
        late = "" if bill.days_late == 0 else f", {bill.days_late} days late"
        written.append(
            f"  {bill.number}  issued {bill.issued_on.isoformat()}  {due}  "
            f"{bill.outstanding.format()} of {bill.total.format()}{late}"
        )
    return written
