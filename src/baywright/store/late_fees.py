"""Charging for lateness: what each overdue bill earns at a stated rate, per month.

A late fee is arithmetic with a policy on top: the open balance, the rate the terms name
in basis points per month, and the days the money is late. The arithmetic lives here and
nowhere else, because a fee that two places compute is a fee that two places disagree
about, and the customer is quoted one of them.

The rule is a straight proportion of a thirty-day month, rounded half up: a bill ten days
late at 1.5% a month carries a third of that month's rate. Nothing is charged inside the
grace period, and nothing is charged on a bill the customer is disputing - the argument is
about whether the money is owed at all, so a fee on top of it is a fee charged twice.

Charging is separate from quoting. The quote is what the report prints; the charge writes
the rows. A run that prints and writes in the same step is a run nobody can check before
it lands on the books.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money, Rounding
from baywright.store import fees, overdue, partners
from baywright.store.history import historical

BASIS_POINTS: Final[int] = 10_000
DAYS_IN_A_MONTH: Final[int] = 30
MAX_RATE_BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class LateFeeQuote:
    """One overdue bill, and what lateness has earned on it."""

    number: str
    customer: str
    currency: str
    open: Money
    days_late: int
    fee: Money
    rate_basis_points: int | None = None


@dataclass(frozen=True, slots=True)
class LateFeeRun:
    """What one pass quoted, and how much of it was written to the books."""

    as_of: date
    rate_basis_points: int | None
    grace_days: int
    charged: int
    total: Money
    quotes: list[LateFeeQuote]
    policy: bool = False


def _check(rate_basis_points: int, grace_days: int) -> None:
    if rate_basis_points <= 0:
        raise ConflictError(
            "a late-fee rate has to be more than nothing", basis_points=rate_basis_points
        )
    if rate_basis_points > MAX_RATE_BASIS_POINTS:
        raise ConflictError(
            "a late-fee rate of more than 100% a month is not a rate anybody agreed",
            basis_points=rate_basis_points,
        )
    if grace_days < 0:
        raise ConflictError("the grace period cannot be negative", grace_days=grace_days)


def fee_for(open_money: Money, *, days_late: int, rate_basis_points: int) -> Money:
    """The fee on one balance: the monthly rate, pro-rated by days, rounded half up."""
    if days_late <= 0 or open_money.cents <= 0:
        return Money(0)
    return open_money.scaled(
        rate_basis_points * days_late,
        BASIS_POINTS * DAYS_IN_A_MONTH,
        rounding=Rounding.HALF_UP,
    )


@historical
def quote(
    tx: Transaction, *, as_of: date, rate_basis_points: int, grace_days: int
) -> list[LateFeeQuote]:
    """What every overdue bill outside the grace period has earned, biggest first.

    A disputed bill is left out: the customer is arguing about the charge itself, so a
    fee on top of it would be charging them for the argument.
    """
    _check(rate_basis_points, grace_days)
    quoted: list[LateFeeQuote] = []
    for entry in overdue.overdue(tx, as_of=as_of):
        if entry.disputed or entry.days_overdue <= grace_days:
            continue
        charged = fee_for(
            entry.open, days_late=entry.days_overdue, rate_basis_points=rate_basis_points
        )
        if charged.cents <= 0:
            continue
        quoted.append(
            LateFeeQuote(
                number=entry.number,
                customer=entry.customer,
                currency=entry.currency,
                open=entry.open,
                days_late=entry.days_overdue,
                fee=charged,
                rate_basis_points=rate_basis_points,
            )
        )
    return sorted(quoted, key=lambda entry: (-entry.fee.cents, entry.number))


@historical
def quote_by_policy(tx: Transaction, *, as_of: date) -> list[LateFeeQuote]:
    """What each overdue bill earned at the rate its own customer was given.

    A customer with no rate recorded is left out entirely: a missing policy means nobody
    assessed them, which is not the same as a policy that charges nothing, and inventing a
    charge for them would be charging money nobody agreed to.
    """
    quoted: list[LateFeeQuote] = []
    for entry in overdue.overdue(tx, as_of=as_of):
        if entry.disputed:
            continue
        found = partners.find_by_code(tx, entry.customer) if entry.customer else None
        if found is None or found.late_fee_basis_points is None:
            continue
        grace = found.late_fee_grace_days or 0
        if entry.days_overdue <= grace:
            continue
        charged = fee_for(
            entry.open, days_late=entry.days_overdue, rate_basis_points=found.late_fee_basis_points
        )
        if charged.cents <= 0:
            continue
        quoted.append(
            LateFeeQuote(
                number=entry.number,
                customer=entry.customer,
                currency=entry.currency,
                open=entry.open,
                days_late=entry.days_overdue,
                fee=charged,
                rate_basis_points=found.late_fee_basis_points,
            )
        )
    return sorted(quoted, key=lambda entry: (-entry.fee.cents, entry.number))


def charge_all(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    as_of: date,
    rate_basis_points: int | None = None,
    grace_days: int = 0,
    record: bool = False,
    use_policy: bool = False,
) -> LateFeeRun:
    """Quote the fees, and write them as charges when ``record`` is set.

    One rate for the whole run and each customer's own policy are two different
    questions, so asking for both is refused rather than silently preferring one.
    """
    if use_policy and rate_basis_points is not None:
        raise ConflictError(
            "give a rate or use the customers' policies, not both", basis_points=rate_basis_points
        )
    if use_policy:
        quoted = quote_by_policy(tx, as_of=as_of)
    else:
        if rate_basis_points is None:
            raise ConflictError("a late-fee run needs a rate or the customers' policies")
        quoted = quote(tx, as_of=as_of, rate_basis_points=rate_basis_points, grace_days=grace_days)
    charged = 0
    total = Money(0)
    for entry in quoted:
        total += entry.fee
        if not record:
            continue
        rate = entry.rate_basis_points or 0
        fees.charge(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            number=entry.number,
            amount=entry.fee,
            reason=f"late fee: {entry.days_late} days at {rate / 100:.2f}% a month",
            charged_on=as_of,
        )
        charged += 1
    return LateFeeRun(
        as_of=as_of,
        rate_basis_points=rate_basis_points,
        grace_days=grace_days,
        charged=charged,
        total=total,
        quotes=quoted,
        policy=use_policy,
    )
