"""The Monday routine in one pass: what the book looks like and what to do about it.

Three things happen every week in a business that collects money: somebody looks at the
book, somebody writes to the customers nobody has asked lately, and somebody charges the
late fee the terms allow. Done separately they drift - a letter goes out on Monday for a
bill that was paid on Sunday, and a fee lands on a bill that was already disputed.

So this prepares all three together, from the same day and the same read: the receivables
page, the letters that would go out, and the fees the customers' own policies earn. It
writes nothing unless asked, and when asked it writes through the same commands an
operator would run one at a time, so a brief can never do something the individual
commands could not.

A bill that turns out not to want a letter is skipped, not fatal: one customer settling
their account must not stop the rest of the morning.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import sum_money
from baywright.store import ar, calls, dunning, holds, late_fees, overdue
from baywright.store import chase as chase_store
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class Brief:
    """One morning's picture, and what was written when it was acted on."""

    as_of: date
    book: ar.Receivables
    calls: list[calls.Call]
    letters: list[dunning.Letter]
    fees: late_fees.LateFeeRun
    letters_recorded: int
    fees_recorded: int
    candidates: list[overdue.OverdueInvoice] = field(default_factory=list)
    holds: holds.HoldReport | None = None


def _draft_one(tx: Transaction, *, number: str, as_of: date) -> dunning.Letter | None:
    """One letter, or nothing when the bill no longer wants one."""
    try:
        return dunning.draft(tx, number=number, as_of=as_of)
    except ConflictError:
        return None


def _letters(tx: Transaction, *, as_of: date, within_days: int) -> list[dunning.Letter]:
    """The letters that would go out today, skipping any bill that no longer wants one."""
    drafted = [
        _draft_one(tx, number=entry.number, as_of=as_of)
        for entry in chase_store.unchased(tx, as_of=as_of, within_days=within_days)
    ]
    return [letter for letter in drafted if letter is not None]


@historical
def prepare(tx: Transaction, *, as_of: date, within_days: int = 14, weeks: int = 4) -> Brief:
    """Read the book, draft the letters and quote the fees, writing nothing."""
    quotes = late_fees.quote_by_policy(tx, as_of=as_of)
    quoted = late_fees.LateFeeRun(
        as_of=as_of,
        rate_basis_points=None,
        grace_days=0,
        charged=0,
        total=sum_money([entry.fee for entry in quotes]),
        quotes=quotes,
        policy=True,
    )
    return Brief(
        as_of=as_of,
        book=ar.report(tx, as_of=as_of, within_days=within_days, weeks=weeks),
        calls=calls.calls(tx, as_of=as_of, within_days=within_days),
        letters=_letters(tx, as_of=as_of, within_days=within_days),
        fees=quoted,
        letters_recorded=0,
        fees_recorded=0,
        candidates=overdue.write_off_candidates(tx, as_of=as_of),
        holds=holds.report(tx, as_of=as_of),
    )


def apply(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    as_of: date,
    within_days: int = 14,
    weeks: int = 4,
) -> Brief:
    """Do the morning: log a reminder for each letter and charge the late fees."""
    run = dunning.chase(
        tx, ids=ids, clock=clock, actor=actor, as_of=as_of, within_days=within_days, record=True
    )
    charged = late_fees.charge_all(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        as_of=as_of,
        use_policy=True,
        record=True,
    )
    return Brief(
        as_of=as_of,
        book=ar.report(tx, as_of=as_of, within_days=within_days, weeks=weeks),
        calls=calls.calls(tx, as_of=as_of, within_days=within_days),
        letters=run.letters,
        fees=charged,
        letters_recorded=run.recorded,
        fees_recorded=charged.charged,
        candidates=overdue.write_off_candidates(tx, as_of=as_of),
        holds=holds.report(tx, as_of=as_of),
    )
