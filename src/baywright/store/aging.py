"""How long each open invoice has been open: the aging report.

A total says how much is owed. It does not say whether that money is late, and the
two questions have different answers: one invoice a week old and five invoices a
hundred days old owe the same amount and mean very different things. So each open
invoice is placed in a bucket by how many days have passed since it was issued, and
the buckets are the report.

Only what is still open is aged. An invoice paid in full, or credited to nothing, has
no age: it is closed, and a report that counted it would show a debt that no longer
exists. The open figure is the same balance the payment refusal uses, so an invoice
this report calls closed cannot later refuse a payment for being over the balance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.money import Money
from baywright.store import balance, invoicing, warehouse
from baywright.store.history import historical

Bands = tuple[tuple[str, int, int | None], ...]

# The bands most businesses read: a month, two, three, and everything older. A business
# on 15-day terms reads different bands, so the edges are an argument - but the default
# stays the one everyone recognises, and the last band is always open-ended.
BUCKETS: Final[Bands] = (
    ("0-30", 0, 30),
    ("31-60", 31, 60),
    ("61-90", 61, 90),
    ("90+", 91, None),
)
MAX_EDGES: Final[int] = 6


def bands_from(spec: str) -> Bands:
    """Turn the edges an operator types into bands: ``15,30,60`` is 0-15, 16-30, 31-60, 60+.

    The edges are the last day of each band, in days, and the last band has no end. They
    have to be positive and strictly rising, because a band that ends before it starts
    would silently swallow invoices, and the report would be wrong in a way nobody could
    see from its own numbers.
    """
    edges: list[int] = []
    for piece in spec.split(","):
        text = piece.strip()
        if not text.isdigit():
            raise ConflictError("a band edge has to be a whole number of days", value=piece)
        edges.append(int(text))
    if not edges:
        raise ConflictError("a band edge has to be a whole number of days", value=spec)
    if len(edges) > MAX_EDGES:
        raise ConflictError("that is more bands than a report can be read with", limit=MAX_EDGES)
    if any(edge <= 0 for edge in edges):
        raise ConflictError("a band edge has to be more than nothing", value=spec)
    if edges != sorted(set(edges)):
        raise ConflictError("band edges have to rise, with no repeats", value=spec)
    bands: list[tuple[str, int, int | None]] = []
    low = 0
    for edge in edges:
        bands.append((f"{low}-{edge}", low, edge))
        low = edge + 1
    bands.append((f"{low}+", low, None))
    return tuple(bands)


@dataclass(frozen=True, slots=True)
class OpenInvoice:
    """One invoice that still owes money, and how long it has been owed."""

    number: str
    issued_on: date
    days_open: int
    currency: str
    open: Money
    customer: str = ""
    disputed: bool = False


@dataclass(frozen=True, slots=True)
class AgingBucket:
    """One band of the report: how many invoices, and how much they owe."""

    label: str
    count: int
    currency: str
    open: Money
    promised: Money = Money(0)
    held_money: Money = Money(0)


def label_for(days: int, bands: Bands = BUCKETS) -> str:
    """The band a number of days falls in, which is the last one when it is old."""
    for label, low, high in bands:
        if days >= low and (high is None or days <= high):
            return label
    return bands[0][0]


@historical
def open_invoices(
    tx: Transaction, *, as_of: date, customer: str | None = None
) -> list[OpenInvoice]:
    """Every invoice that still owes money, oldest first, aged to one day.

    The balance comes from ``store/balance.py`` and is not written again here: an
    aging report that computed the figure itself would go on counting invoices that
    were paid, credited or written off, which is the one thing it must not do.
    """
    offset = warehouse.offset_hours(tx)
    found: list[OpenInvoice] = []
    for invoice in invoicing.list_invoices(tx):
        if customer is not None and invoice.customer_code != customer:
            continue
        open_money = balance.outstanding_of(tx, invoice.id)
        if open_money.cents == 0:
            continue
        issued_on = day_of(from_text(invoice.issued_at), offset_hours=offset)
        found.append(
            OpenInvoice(
                number=invoice.number,
                issued_on=issued_on,
                days_open=max(0, (as_of - issued_on).days),
                currency=invoice.currency,
                open=open_money,
                customer=invoice.customer_code or "",
                disputed=invoice.disputed_at is not None,
            )
        )
    return found


@historical
def buckets(
    tx: Transaction,
    *,
    as_of: date,
    customer: str | None = None,
    bands: Bands = BUCKETS,
    promised: dict[str, int] | None = None,
) -> tuple[AgingBucket, ...]:
    """The open invoices grouped into the bands, every band present even when empty.

    ``promised`` carries the open cents per invoice that a customer has given a date for,
    so a band can say how much of its money is expected on a promise rather than on hope.
    """
    totals: dict[str, list[int]] = {label: [0, 0, 0, 0] for label, _low, _high in bands}
    currency = ""
    for invoice in open_invoices(tx, as_of=as_of, customer=customer):
        band = label_for(invoice.days_open, bands)
        totals[band][0] += 1
        totals[band][1] += invoice.open.cents
        totals[band][3] += max(0, -invoice.open.cents)
        if promised is not None:
            totals[band][2] += promised.get(invoice.number, 0)
        currency = currency or invoice.currency
    return tuple(
        AgingBucket(
            label=label,
            count=count,
            currency=currency,
            open=Money(cents),
            promised=Money(on_promise),
            held_money=Money(held),
        )
        for label, (count, cents, on_promise, held) in totals.items()
    )


@dataclass(frozen=True, slots=True)
class BandShift:
    """One band then and now: whether the money in it grew, shrank or stayed put."""

    label: str
    before: Money
    after: Money

    @property
    def moved(self) -> Money:
        """How much the band changed; negative when it shrank, which is the good direction."""
        return Money(self.after.cents - self.before.cents)


@historical
def shift(
    tx: Transaction,
    *,
    as_of: date,
    days: int,
    bands: Bands = BUCKETS,
) -> list[BandShift]:
    """Each band now against the same band that many days ago.

    An ageing report is a photograph; the question that gets asked about it is whether the old
    money is growing. Comparing two photographs of the same book answers that, and it answers
    it per band, because the total can stay flat while the ninety-day column quietly doubles.
    """
    if days < 1:
        raise ConflictError("the comparison needs at least one day", days=days)
    earlier = as_of - timedelta(days=days)
    # Only the bills that existed then count: a bill issued since would otherwise appear in
    # both photographs, and the comparison would say the old money never moved.
    before: dict[str, Money] = {label: Money(0) for label, _low, _high in bands}
    for invoice in open_invoices(tx, as_of=earlier):
        if invoice.issued_on > earlier:
            continue
        before[label_for(invoice.days_open, bands)] += invoice.open
    after = {bucket.label: bucket.open for bucket in buckets(tx, as_of=as_of, bands=bands)}
    return [
        BandShift(label=label, before=before.get(label, Money(0)), after=after.get(label, Money(0)))
        for label in [label for label, _low, _high in bands]
    ]


@dataclass(frozen=True, slots=True)
class CustomerAging:
    """One customer's debt, split into the same bands the whole report uses."""

    customer: str
    currency: str
    counts: tuple[int, ...]
    amounts: tuple[Money, ...]
    open: Money
    disputed: Money = Money(0)
    promised: Money = Money(0)
    held_money: Money = Money(0)


@historical
def by_customer(
    tx: Transaction,
    *,
    as_of: date,
    bands: Bands = BUCKETS,
    promised: dict[str, int] | None = None,
) -> list[CustomerAging]:
    """Every customer that owes something, the ones who owe the most first.

    The bands and the amounts are the ones the whole report uses, grouped by who owes:
    the totals answer "how much is late", this answers "who is late", which is the
    question someone picks up the phone about. A customer's line adds up to the open
    figure the balances report prints for them, because both read the same balance.
    """
    labels = [label for label, _low, _high in bands]
    totals: dict[str, list[int]] = {}
    currency = ""
    for invoice in open_invoices(tx, as_of=as_of):
        row = totals.setdefault(invoice.customer, [0] * (len(labels) + 4))
        row[labels.index(label_for(invoice.days_open, bands))] += invoice.open.cents
        row[-4] += max(0, -invoice.open.cents)
        row[-3] += invoice.open.cents
        if invoice.disputed:
            row[-2] += invoice.open.cents
        if promised is not None:
            row[-1] += promised.get(invoice.number, 0)
        currency = currency or invoice.currency
    found = [
        CustomerAging(
            customer=code,
            currency=currency,
            counts=tuple(values[: len(labels)]),
            amounts=tuple(Money(cents) for cents in values[: len(labels)]),
            open=Money(values[-3]),
            held_money=Money(values[-4]),
            disputed=Money(values[-2]),
            promised=Money(values[-1]),
        )
        for code, values in totals.items()
    ]
    return sorted(found, key=lambda entry: (-entry.open.cents, entry.customer))
