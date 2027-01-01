"""Who is stopped, why, for how long, and what they owe while stopped.

A hold is easy to put on and easy to forget. The customer stops ordering, nobody notices for
a fortnight, and the reason written on the record is the only thing that explains it to the
next person. This page is that record read back: every customer currently held, the words
somebody wrote, how long ago, and how much money is sitting behind the stop.

It also says who has earned one. A customer who is past their limit and has sent nothing for
a month is the case a hold exists for, and the page names them as a suggestion rather than
acting: stopping a customer is a decision about a relationship, and the page's job is to put
the decision in front of somebody, not to make it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.spec.enums import PartnerRole
from baywright.store import exposure, partners, payments, warehouse
from baywright.store.history import historical

# One page of partners is what this reads; a bigger book wants a window.

DEFAULT_QUIET_DAYS: Final[int] = 30


@dataclass(frozen=True, slots=True)
class HeldCustomer:
    """One customer stopped by a person, with the reason they were stopped."""

    customer: str
    name: str
    reason: str
    since: date
    days: int
    open: Money
    limit: Money | None
    review_on: date | None = None
    review_due: bool = False


@dataclass(frozen=True, slots=True)
class SuggestedHold:
    """A customer who is over their limit and quiet, offered for a decision."""

    customer: str
    name: str
    open: Money
    limit: Money
    over: Money
    days_since_payment: int | None


@dataclass(frozen=True, slots=True)
class HoldReport:
    """The holds in force and the ones the book is asking for."""

    as_of: date
    entries: list[HeldCustomer]
    money: Money
    suggested: list[SuggestedHold]
    quiet_days: int
    review_due: int = 0


def _open_by_customer(tx: Transaction) -> dict[str, Money]:
    """The open money per customer code, read once from the exposure page."""
    return {entry.customer: entry.open for entry in exposure.report(tx).customers}


def _held(tx: Transaction, *, as_of: date, open_by: dict[str, Money]) -> list[HeldCustomer]:
    """Every customer whose record carries a hold, the longest-held first."""
    found: list[HeldCustomer] = []
    for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER):
        if partner.credit_hold_at is None:
            continue
        since = warehouse.calendar_day(tx, partner.credit_hold_at)
        found.append(
            HeldCustomer(
                customer=partner.code,
                name=partner.name,
                reason=partner.credit_hold_reason or "",
                since=since,
                days=max(0, (as_of - since).days),
                open=open_by.get(partner.code, Money(0)),
                limit=partner.credit_limit,
                review_on=partner.credit_hold_review_on,
                review_due=(
                    partner.credit_hold_review_on is not None
                    and partner.credit_hold_review_on <= as_of
                ),
            )
        )
    return sorted(found, key=lambda entry: (-entry.days, entry.customer))


def _suggested(tx: Transaction, *, as_of: date, quiet_days: int) -> list[SuggestedHold]:
    """Over the limit, quiet for a while, and not held yet: the cases worth deciding."""
    found: list[SuggestedHold] = []
    for entry in exposure.report(tx, over_only=True).customers:
        partner = partners.find_by_code(tx, entry.customer)
        if partner is None or partner.credit_hold_at is not None:
            continue
        if entry.limit is None:
            continue
        last_paid = payments.last_for_customer(tx, customer=entry.customer)
        quiet = None if last_paid is None else max(0, (as_of - last_paid).days)
        if quiet is not None and quiet < quiet_days:
            continue
        found.append(
            SuggestedHold(
                customer=entry.customer,
                name=entry.name,
                open=entry.open,
                limit=entry.limit,
                over=Money(entry.open.cents - entry.limit.cents),
                days_since_payment=quiet,
            )
        )
    return sorted(found, key=lambda entry: (-entry.over.cents, entry.customer))


@historical
def report(tx: Transaction, *, as_of: date, quiet_days: int = DEFAULT_QUIET_DAYS) -> HoldReport:
    """Read the holds in force and the ones the book is asking for."""
    open_by = _open_by_customer(tx)
    entries = _held(tx, as_of=as_of, open_by=open_by)
    return HoldReport(
        as_of=as_of,
        entries=entries,
        money=sum_money([entry.open for entry in entries]),
        suggested=_suggested(tx, as_of=as_of, quiet_days=quiet_days),
        quiet_days=quiet_days,
        review_due=sum(1 for entry in entries if entry.review_due),
    )
