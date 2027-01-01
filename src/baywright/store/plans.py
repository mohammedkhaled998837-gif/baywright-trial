"""Splitting a bill into instalments: the dates, and the money on each.

A customer who cannot pay in one go can usually pay in three, and the difference between a
plan and a hope is that the dates are written down. This turns one balance into a series
of dated amounts, and - when asked to - records them as promises, so the same report that
judges every other promise judges these.

The split conserves every cent. Three instalments of a hundred do not divide evenly, and
the extra cent goes on the first one rather than being lost or quietly rounded into the
last: the sum of the instalments is the balance, always, because a plan that adds up to
less than the bill is a plan that leaves a remainder nobody is chasing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.store import balance, invoicing, promises
from baywright.store.history import historical

MIN_PARTS: Final[int] = 2
MAX_PARTS: Final[int] = 12
DEFAULT_EVERY_DAYS: Final[int] = 30


@dataclass(frozen=True, slots=True)
class Instalment:
    """One dated part of a split balance."""

    part: int
    on: date
    amount: Money


@dataclass(frozen=True, slots=True)
class PlanProgress:
    """One plan as it stands: how many parts were paid, missed, and are still to come."""

    invoice: str
    customer: str
    parts: int
    kept: int
    missed: int
    upcoming: int
    next_on: date | None
    outstanding: Money

    @property
    def at_risk(self) -> bool:
        """Whether the customer has missed a part and still owes money on the bill."""
        return self.missed > 0 and self.outstanding.cents > 0


INSTALMENT_NOTE: Final[str] = "instalment "


@historical
def progress(tx: Transaction, *, as_of: date, limit: int | None = None) -> list[PlanProgress]:
    """Every plan on the book, the ones that have slipped first.

    A plan is a set of promises on one bill, written when it was agreed, so the page reads
    the promises back rather than storing a second copy of the schedule: a part is kept when
    the promise was kept, missed when it was broken, and still to come while its day has not
    arrived. The money shown is what the bill still owes, because that is the figure that
    matters once a plan has slipped - the parts are only how it was meant to be paid.
    """
    found: dict[str, list[promises.PromiseStatus]] = {}
    for status in promises.promises(tx, as_of=as_of, limit=limit):
        if not (status.promise.note or "").startswith(INSTALMENT_NOTE):
            continue
        found.setdefault(status.promise.invoice_number, []).append(status)
    rows: list[PlanProgress] = []
    for number, judged in found.items():
        kept = sum(1 for status in judged if status.kept)
        missed = sum(1 for status in judged if status.broken)
        upcoming = [status for status in judged if not status.kept and not status.broken]
        rows.append(
            PlanProgress(
                invoice=number,
                customer=judged[0].promise.customer,
                parts=len(judged),
                kept=kept,
                missed=missed,
                upcoming=len(upcoming),
                next_on=min(
                    (status.promise.promised_on for status in upcoming),
                    default=None,
                ),
                outstanding=Money(judged[0].open),
            )
        )
    return sorted(
        rows,
        key=lambda row: (not row.at_risk, row.next_on or date.max, row.invoice),
    )


def schedule(*, open_money: Money, parts: int, first_on: date, every_days: int) -> list[Instalment]:
    """The dates and amounts of a plan, splitting the balance without losing a cent."""
    if parts < MIN_PARTS:
        raise ConflictError(
            "a plan needs at least two parts: one part is just a promise", parts=parts
        )
    if parts > MAX_PARTS:
        raise ConflictError(
            f"a plan of more than {MAX_PARTS} parts is a different conversation", parts=parts
        )
    if every_days < 1:
        raise ConflictError("instalments have to be at least a day apart", every_days=every_days)
    if open_money.cents <= 0:
        raise ConflictError("there is nothing to split: this bill owes nothing")
    amounts = open_money.allocate([1] * parts)
    return [
        Instalment(part=index + 1, on=first_on + timedelta(days=every_days * index), amount=amount)
        for index, amount in enumerate(amounts)
    ]


def quote(
    tx: Transaction,
    *,
    number: str,
    parts: int,
    first_on: date,
    every_days: int = DEFAULT_EVERY_DAYS,
) -> list[Instalment]:
    """The plan for one bill, judged against what it owes right now."""
    invoice = invoicing.require_by_number(tx, number)
    if invoice.voided_at is not None:
        raise ConflictError("this invoice is void: there is nothing to split", number=number)
    if invoice.disputed_at is not None:
        raise ConflictError(
            "this invoice is disputed: settle the question before agreeing a plan", number=number
        )
    if first_on < invoice.period_start:
        raise ConflictError(
            "a plan cannot start before the period it bills for",
            number=number,
            first_on=first_on.isoformat(),
        )
    return schedule(
        open_money=balance.outstanding_of(tx, invoice.id),
        parts=parts,
        first_on=first_on,
        every_days=every_days,
    )


def record(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    parts: int,
    first_on: date,
    every_days: int = DEFAULT_EVERY_DAYS,
    note: str | None = None,
) -> list[promises.Promise]:
    """Record every instalment of a plan as a promise on the bill."""
    plan = quote(tx, number=number, parts=parts, first_on=first_on, every_days=every_days)
    return [
        promises.record(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            number=number,
            promised_on=entry.on,
            note=note or f"instalment {entry.part} of {len(plan)}",
        )
        for entry in plan
    ]
