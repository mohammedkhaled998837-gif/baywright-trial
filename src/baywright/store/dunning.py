"""The letter that asks a customer for money that is late, drafted from the books.

Recording a reminder says that one went out; this composes what it says. The words are
built from figures the store already owns - the open balance, the due date, the days past
it - so a letter can never quote a number the invoice does not show. The last reminder is
read back from the reminder rows, so a second letter can say it is a follow-up instead of
pretending the first one never happened.

A letter is refused where a reminder is refused, and for one more reason: a bill the
customer is disputing is not chased. Arguing about a charge and demanding the same money
in the same week is how a dispute turns into a complaint.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.store import balance, invoicing, partners, promises, reminders, warehouse
from baywright.store import chase as chase_store
from baywright.store.history import historical

FRIENDLY: Final[str] = "friendly"
FIRM: Final[str] = "firm"
TONES: Final[tuple[str, ...]] = (FRIENDLY, FIRM)
AUTO: Final[str] = "auto"
TONE_CHOICES: Final[tuple[str, ...]] = (AUTO, FRIENDLY, FIRM)
SIGN_OFF: Final[str] = "Kind regards,\nBaywright"


@dataclass(frozen=True, slots=True)
class Letter:
    """One drafted reminder letter, with the figures it was written from."""

    number: str
    customer: str
    customer_name: str
    currency: str
    open: Money
    due_on: date | None
    days_overdue: int
    tone: str
    last_reminded_on: date | None
    subject: str
    body: str


def _name_of(tx: Transaction, code: str | None) -> tuple[str, str]:
    """The customer's code and the name to address the letter to."""
    if code is None:
        return "", "the customer"
    found = partners.find_by_code(tx, code)
    return code, "the customer" if found is None else found.name


def _lateness(letter_due: date | None, as_of: date) -> int:
    """Days past the due date, or zero when no date was agreed."""
    if letter_due is None:
        return 0
    return max((as_of - letter_due).days, 0)


def _subject(number: str, owed: Money, currency: str, due_on: date | None) -> str:
    if due_on is None:
        return f"Invoice {number}: {owed.format()} {currency} still open"
    return f"Invoice {number}: {owed.format()} {currency} due {due_on.isoformat()}"


def _friendly_body(
    *, name: str, number: str, owed: Money, currency: str, due_on: date | None, days: int
) -> str:
    asked = f"Invoice {number} for {owed.format()} {currency} is still open"
    if due_on is not None and days > 0:
        asked += f" and was due on {due_on.isoformat()}, {days} days ago"
    return (
        f"Dear {name},\n\n"
        f"Our records show {asked}.\n\n"
        "If the payment has already gone out, please ignore this note and accept our thanks.\n\n"
        f"{SIGN_OFF}"
    )


def _firm_body(
    *, name: str, number: str, owed: Money, currency: str, due_on: date | None, days: int
) -> str:
    asked = f"Invoice {number} for {owed.format()} {currency}"
    if due_on is None:
        asked += " is still open and has no agreed payment date"
    else:
        asked += f" was due on {due_on.isoformat()} and is now {days} days past that date"
    return (
        f"Dear {name},\n\n"
        f"{asked}.\n\n"
        "Please arrange payment, or tell us what is holding it up, within the next seven days.\n\n"
        f"{SIGN_OFF}"
    )


def _body(
    *, tone: str, name: str, number: str, owed: Money, currency: str, due_on: date | None, days: int
) -> str:
    build = _firm_body if tone == FIRM else _friendly_body
    return build(name=name, number=number, owed=owed, currency=currency, due_on=due_on, days=days)


@historical
def choose_tone(tx: Transaction, *, customer: str, as_of: date) -> str:
    """The tone a customer's record has earned: firm once a promise has been missed.

    A customer who gave a date and let it pass is being asked a second time, and a letter
    that reads like the first one teaches them that the dates do not matter. A customer
    with no broken promise gets the friendly letter, because assuming the worst of somebody
    who has done nothing wrong is how a good customer becomes a careful one.
    """
    if not customer:
        return FRIENDLY
    for record in promises.reliability(tx, as_of=as_of):
        if record.customer == customer:
            return FIRM if record.broken else FRIENDLY
    return FRIENDLY


@historical
def draft(tx: Transaction, *, number: str, as_of: date, tone: str = FRIENDLY) -> Letter:
    """Compose the reminder letter for one invoice, refusing one that should not be sent."""
    if tone == AUTO:
        invoice = invoicing.require_by_number(tx, number)
        tone = choose_tone(tx, customer=invoice.customer_code or "", as_of=as_of)
    if tone not in TONES:
        raise ConflictError(
            f"unknown tone {tone!r}: choose one of {', '.join(TONE_CHOICES)}", tone=tone
        )
    invoice = invoicing.require_by_number(tx, number)
    if invoice.voided_at is not None:
        raise ConflictError("this invoice is void: there is nothing to ask for", number=number)
    if invoice.disputed_at is not None:
        raise ConflictError(
            "this invoice is disputed: settle the question before asking for the money",
            number=number,
        )
    owed = balance.outstanding_of(tx, invoice.id)
    if owed.cents <= 0:
        raise ConflictError("this invoice owes nothing: there is nothing to ask for", number=number)
    due_on = None if invoice.due_on is None else date.fromisoformat(invoice.due_on)
    days = _lateness(due_on, as_of)
    code, name = _name_of(tx, invoice.customer_code)
    sent = reminders.reminders(tx, number=number)
    last = warehouse.calendar_day(tx, sent[0].sent_at) if sent else None
    body = _body(
        tone=tone,
        name=name,
        number=number,
        owed=owed,
        currency=invoice.currency,
        due_on=due_on,
        days=days,
    )
    if last is not None:
        body = body.replace(
            f"{SIGN_OFF}",
            f"This is a follow-up to our note of {last.isoformat()}.\n\n{SIGN_OFF}",
        )
    return Letter(
        number=invoice.number,
        customer=code,
        customer_name=name,
        currency=invoice.currency,
        open=owed,
        due_on=due_on,
        days_overdue=days,
        tone=tone,
        last_reminded_on=last,
        subject=_subject(invoice.number, owed, invoice.currency, due_on),
        body=body,
    )


@dataclass(frozen=True, slots=True)
class ChaseRun:
    """What one pass of chasing produced: the letters, and how many were recorded."""

    as_of: date
    within_days: int
    tone: str
    recorded: int
    letters: list[Letter]


def chase(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    as_of: date,
    within_days: int = 14,
    tone: str = FRIENDLY,
    record: bool = False,
    customer: str | None = None,
) -> ChaseRun:
    """Draft the letter for every bill that needs one today, and optionally log it.

    The list comes from :func:`baywright.store.chase.unchased`, which is the one place
    that decides what "needs a reminder" means, so the batch cannot drift from the report
    an operator reads. A bill that turns out not to want a letter by the time it is drafted
    - paid in the meantime, disputed, void - is skipped rather than aborting the batch:
    one customer settling their account must not stop the other letters going out.
    """
    letters: list[Letter] = []
    recorded = 0
    for entry in chase_store.unchased(tx, as_of=as_of, within_days=within_days):
        if customer is not None and entry.customer != customer:
            continue
        try:
            letter = draft(tx, number=entry.number, as_of=as_of, tone=tone)
        except ConflictError:
            continue
        letters.append(letter)
        if record:
            reminders.remind(
                tx,
                ids=ids,
                clock=clock,
                actor=actor,
                number=letter.number,
                note=f"{tone} letter drafted",
            )
            recorded += 1
    return ChaseRun(
        as_of=as_of, within_days=within_days, tone=tone, recorded=recorded, letters=letters
    )
