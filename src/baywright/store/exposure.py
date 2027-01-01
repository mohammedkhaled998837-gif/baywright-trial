"""How much of the book each customer is holding, against the limit they were given.

A credit limit is only a control if somebody can see it being approached. This adds up the
open money per customer from the invoices themselves - not from a stored running total,
which drifts - and puts it beside the limit recorded on the partner.

Two things are deliberately counted. A disputed bill still occupies the customer's
exposure: the argument is about whether the charge is right, and until it is settled the
money is still owed, so pretending otherwise would free the limit for more of the same.
A customer with no limit recorded is reported as unlimited rather than at zero: a missing
limit means nobody assessed them, which is a different fact from a limit of nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.money import Money
from baywright.store import balance, invoicing, partners
from baywright.store.history import historical

# One page of invoices is what this reads; a bigger book wants a window.


@dataclass(frozen=True, slots=True)
class CustomerExposure:
    """One customer's open money beside the limit they were given."""

    customer: str
    name: str
    limit: Money | None
    open: Money
    headroom: Money | None
    over: bool


@dataclass(frozen=True, slots=True)
class ExposureReport:
    """The whole book: who is over, who is close, and what nobody has a limit on."""

    customers: list[CustomerExposure]
    limited: int
    over_limit: int
    open_with_limits: Money
    open_without_limits: Money


def _open_by_customer(tx: Transaction) -> dict[str, Money]:
    """The open money per customer code, added up from the open invoices."""
    totals: dict[str, Money] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents == 0:
            continue
        code = invoice.customer_code or ""
        totals[code] = totals.get(code, Money(0)) + owed
    return totals


@dataclass(frozen=True, slots=True)
class CreditHold:
    """Whether a customer's order should wait for money, and on what figures.

    A hold is not a stored flag somebody has to remember to clear: it is the limit and the
    open money read at the moment the question is asked, so paying a bill lifts it and
    issuing a new one puts it back. A customer with no limit is never held - nobody assessed
    them, and a warehouse that stops taking their orders is a decision, not an accident.
    """

    customer: str
    limit: Money | None
    open: Money
    manual: bool = False
    reason: str | None = None

    @property
    def over_limit(self) -> bool:
        """Whether the customer is past the limit they were given."""
        return self.limit is not None and self.open.cents > self.limit.cents

    @property
    def headroom(self) -> Money | None:
        """Credit still available, including when the last bill has been paid."""
        return None if self.limit is None else Money(max(0, self.limit.cents - self.open.cents))

    @property
    def held(self) -> bool:
        """Whether new orders should wait: a person stopped them, or the money did."""
        return self.manual or self.over_limit

    @property
    def over(self) -> Money:
        """How far past the limit the customer is; zero when they are inside it."""
        if self.limit is None:
            return Money(0)
        return Money(max(self.open.cents - self.limit.cents, 0))


@dataclass(frozen=True, slots=True)
class LimitAdvice:
    """What the customer's own billing says their limit should be, and how it was worked out."""

    customer: str
    months: int
    billed: Money
    monthly: Money
    terms_days: int
    suggested: Money


@historical
def suggest_limit(
    tx: Transaction,
    *,
    customer: str,
    as_of: date,
    months: int = 6,
    factor: Decimal = Decimal("1.5"),
) -> LimitAdvice | None:
    """A limit worked out from what the customer is billed, or nothing when they are new.

    A limit nobody can justify is a number somebody guessed. This starts from the customer's
    own history: what they were billed over the last few months, spread across those months,
    carried for the terms they were given, and then given half again as headroom - because a
    limit that fits an average month exactly is a limit that is breached every busy one. A
    customer with no bills in the window gets no advice at all, since there is nothing to
    base it on and an invented number is worse than an empty field.
    """
    if months < 1:
        raise ConflictError("the advice needs at least one month of history", months=months)
    since = as_of.toordinal() - months * 30
    billed = Money(0)
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        if invoice.customer_code != customer:
            continue
        if invoice.period_start.toordinal() < since:
            continue
        billed += invoice.total
    if billed.cents <= 0:
        return None
    partner = partners.find_by_code(tx, customer)
    terms = (
        30 if partner is None or partner.payment_terms_days is None else partner.payment_terms_days
    )
    monthly = Money(billed.cents // months)
    covered = monthly.cents * terms // 30
    suggested = Money(int(Decimal(covered) * factor))
    return LimitAdvice(
        customer=customer,
        months=months,
        billed=billed,
        monthly=monthly,
        terms_days=terms,
        suggested=suggested,
    )


def hold_for(tx: Transaction, *, customer: str) -> CreditHold:
    """Read one customer's limit and open money as they stand now."""
    found = partners.find_by_code(tx, customer)
    limit = None if found is None else found.credit_limit
    owed = _open_by_customer(tx).get(customer, Money(0))
    return CreditHold(
        customer=customer,
        limit=limit,
        open=owed,
        manual=found is not None and found.credit_hold_at is not None,
        reason=None if found is None else found.credit_hold_reason,
    )


def for_customer(tx: Transaction, *, customer: str) -> CustomerExposure | None:
    """One customer's exposure, or nothing when they hold no open money."""
    for entry in report(tx).customers:
        if entry.customer == customer:
            return entry
    return None


def report(tx: Transaction, *, over_only: bool = False) -> ExposureReport:
    """Every customer with open money, the ones over their limit first.

    ``over_only`` narrows the list to the customers who are over: on a long book the one
    question a Monday needs is who has to be called before the next order ships.
    """
    rows: list[CustomerExposure] = []
    limited = 0
    over_limit = 0
    with_limits = Money(0)
    without_limits = Money(0)
    for code, owed in _open_by_customer(tx).items():
        found = None if code == "" else partners.find_by_code(tx, code)
        limit = None if found is None else found.credit_limit
        if limit is None:
            without_limits += owed
        else:
            limited += 1
            with_limits += owed
        over = limit is not None and owed.cents > limit.cents
        if over:
            over_limit += 1
        if over_only and not over:
            continue
        rows.append(
            CustomerExposure(
                customer=code,
                name=code if found is None else found.name,
                limit=limit,
                open=owed,
                headroom=None if limit is None else Money(max(limit.cents - owed.cents, 0)),
                over=over,
            )
        )
    return ExposureReport(
        customers=sorted(
            rows, key=lambda entry: (not entry.over, -entry.open.cents, entry.customer)
        ),
        limited=limited,
        over_limit=over_limit,
        open_with_limits=with_limits,
        open_without_limits=without_limits,
    )
