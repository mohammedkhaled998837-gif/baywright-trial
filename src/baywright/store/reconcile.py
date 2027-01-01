"""Reading a bank's list of receipts and matching each line to the bill it pays.

A statement is a list of money that arrived; the books are a list of money that is owed.
Reconciling is matching one to the other, and doing it by hand is how a payment lands on
the wrong invoice and stays there. This reads the file, judges every line against the
books, and only then writes.

Every line is judged before anything is written, and a line with a problem is reported
with its number rather than skipped silently: a statement with one bad row is a statement
where somebody has to look, and a run that quietly paid the other eleven would hide that.
A line that would pay more than the bill owes is a problem too - that is usually a typo in
the amount or a payment for a different bill, and either way it is not something to guess.

The same payment is never written twice. A file imported a second time is recognised by
the invoice, the amount, the day and the reference, and every row is reported as already
recorded instead of paying the bill again.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from typing import Final

from baywright.clock import Clock, SystemClock, day_from_text, day_of, local_date
from baywright.csvio import read_csv
from baywright.db.connection import Transaction
from baywright.errors import InputError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.store import balance, invoicing, payments, warehouse

COLUMNS: Final[tuple[str, ...]] = ("paid_on", "amount", "invoice", "reference")


@dataclass(frozen=True, slots=True)
class ImportRow:
    """One line of the file, judged against the books."""

    line: int
    invoice: str
    paid_on: date | None
    amount: Money | None
    reference: str | None
    problem: str | None
    settle: bool = False
    duplicate_detail: str | None = None

    @property
    def payable(self) -> bool:
        """Whether this line can be paid as it stands."""
        return self.problem is None


@dataclass(frozen=True, slots=True)
class ImportPlan:
    """What the file would do to the books, before it does it."""

    rows: list[ImportRow]
    total: Money
    separate: bool = False

    @property
    def payable(self) -> int:
        """How many lines can be paid."""
        return sum(1 for row in self.rows if row.payable)

    @property
    def problems(self) -> int:
        """How many lines have to be looked at by a person."""
        return sum(1 for row in self.rows if not row.payable)


def _money_or_none(text: str) -> Money | None:
    try:
        return Money.parse(text.strip(), field="amount")
    except InputError:
        return None


def _date_or_none(text: str) -> date | None:
    try:
        return day_from_text(text, field="paid-on")
    except InputError:
        return None


def _already_recorded(
    tx: Transaction, *, number: str, amount: Money, paid_on: date, reference: str | None
) -> bool:
    for payment in payments.payments(tx, number=number):
        if payment.amount.cents != amount.cents:
            continue
        if day_of(payment.paid_at, offset_hours=warehouse.offset_hours(tx)) != paid_on:
            continue
        if (payment.reference or None) == reference:
            return True
    return False


def _judge_blank(
    tx: Transaction,
    *,
    line: int,
    customer: str | None,
    paid_on: date,
    amount: Money,
    reference: str | None,
) -> ImportRow:
    """A line with no invoice number: settled across the customer, or a reported problem.

    A statement that does not name the bill is settled across the customer's open bills,
    oldest first - the same walk a transfer takes - but only when the file says whose money
    it is. Without a customer there is nothing to settle against and nothing to guess.
    """
    if customer is None:
        return ImportRow(
            line=line,
            invoice="",
            paid_on=paid_on,
            amount=amount,
            reference=reference,
            problem="no invoice number",
        )
    if not payments.open_invoices_of(tx, customer=customer):
        return ImportRow(
            line=line,
            invoice=customer,
            paid_on=paid_on,
            amount=amount,
            reference=reference,
            problem="the customer owes nothing to settle against",
        )
    return ImportRow(
        line=line,
        invoice=customer,
        paid_on=paid_on,
        amount=amount,
        reference=reference,
        problem=None,
        settle=True,
    )


def _judge(
    tx: Transaction,
    row: dict[str, str],
    line: int,
    *,
    customer: str | None = None,
    separate: bool = False,
) -> ImportRow:
    number = row["invoice"].strip()
    paid_on = _date_or_none(row["paid_on"])
    amount = _money_or_none(row["amount"])
    reference = row["reference"].strip() or None
    problem: str | None = None
    if paid_on is None:
        problem = "the day is not a date (YYYY-MM-DD)"
    elif amount is None or amount.cents <= 0:
        problem = "the amount is not money"
    elif not number:
        return _judge_blank(
            tx,
            line=line,
            customer=customer,
            paid_on=paid_on,
            amount=amount,
            reference=reference,
        )
    else:
        invoice = invoicing.find_by_number(tx, number)
        if invoice is None:
            problem = "no such invoice"
        elif invoice.voided_at is not None:
            problem = "the invoice is void"
        elif not (separate and reference) and _already_recorded(
            tx, number=number, amount=amount, paid_on=paid_on, reference=reference
        ):
            # Checked before the balance: a statement imported twice says the same
            # thing the second time, and "already recorded" is the answer that helps.
            problem = "this payment is already recorded"
        else:
            owed = balance.outstanding_of(tx, invoice.id)
            if owed.cents <= 0:
                problem = "the invoice owes nothing"
            elif amount.cents > owed.cents:
                problem = f"the amount is more than the {owed.format()} still open"
    return ImportRow(
        line=line,
        invoice=number,
        paid_on=paid_on,
        amount=amount,
        reference=reference,
        problem=problem,
    )


def plan(
    tx: Transaction,
    *,
    text: str,
    customer: str | None = None,
    separate: bool = False,
    today: date | None = None,
) -> ImportPlan:
    """Judge every line of a statement, without writing anything.

    ``customer`` lets a line leave the bill number out: the money is then settled across
    that customer's open bills, oldest first, which is what a bank statement usually needs
    because the bank does not know invoice numbers.
    """
    today = today or local_date(SystemClock(), offset_hours=warehouse.offset_hours(tx))
    rows: list[ImportRow] = []
    total = Money(0)
    seen: dict[tuple[str | None, str], str] = {}
    for line, values in read_csv(text, COLUMNS, source="statement"):
        judged = _judge(tx, values, line, customer=customer, separate=separate)
        if judged.paid_on and judged.paid_on > today:
            judged = replace(judged, problem=f"line {line}: {judged.paid_on} is in the future")
        elif judged.reference and not separate:
            invoice = invoicing.find_by_number(tx, values["invoice"].strip())
            code = invoice.customer_code if invoice else customer
            key = (code, judged.reference)
            duplicate = payments.duplicate(tx, *key) or seen.get(key)
            if duplicate:
                judged = replace(
                    judged,
                    problem=judged.problem
                    if judged.problem == "this payment is already recorded"
                    else duplicate,
                    duplicate_detail=duplicate,
                )
            elif judged.payable:
                seen[key] = (
                    f"reference {judged.reference} already recorded on {judged.paid_on} "
                    f"for {judged.invoice} in line {line}. Use --separate for a separate payment"
                )
        if judged.payable and judged.amount is not None:
            total += judged.amount
        rows.append(judged)
    return ImportPlan(rows=rows, total=total, separate=separate)


def apply(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, plan_in: ImportPlan) -> int:
    """Write the payments for the clean lines and hand back how many were written."""
    written = 0
    for row in plan_in.rows:
        if not row.payable or row.paid_on is None or row.amount is None:
            continue
        if row.settle:
            payments.settle(
                tx,
                ids=ids,
                clock=clock,
                actor=actor,
                customer=row.invoice,
                amount=row.amount,
                reference=row.reference,
                on=row.paid_on,
                separate=plan_in.separate,
            )
            written += 1
            continue
        payments.pay(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            number=row.invoice,
            amount=row.amount,
            reference=row.reference,
            on=row.paid_on,
            separate=plan_in.separate,
        )
        written += 1
    return written
