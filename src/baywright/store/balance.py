"""Signed balances, cash receipts, allowances and tax for each invoice.

The issued amount stays intact. A cancellation removes a receipt from active
cash. The other dated entries change the balance in their own direction.
A negative balance can be refunded or transferred to another invoice.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing


def paid_of(tx: Transaction, invoice_id: str) -> Money:
    """The money received against one invoice, which is zero when none has."""
    row: sqlite3.Row | None = tx.query_one(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM active_payment WHERE invoice_id = ?",
        (invoice_id,),
    )
    return Money(0 if row is None else int(row["total"]))


def credited_of(tx: Transaction, invoice_id: str) -> Money:
    """What has been taken off one invoice, which is zero when nothing has."""
    row: sqlite3.Row | None = tx.query_one(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM invoice_credit WHERE invoice_id = ?",
        (invoice_id,),
    )
    return Money(0 if row is None else int(row["total"]))


def written_off_of(tx: Transaction, invoice_id: str) -> Money:
    """What has been given up on for one invoice, which is zero when nothing has."""
    row: sqlite3.Row | None = tx.query_one(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM writeoff_entry WHERE invoice_id = ?",
        (invoice_id,),
    )
    return Money(0 if row is None else int(row["total"]))


def fees_of(tx: Transaction, invoice_id: str) -> Money:
    """What has been added to one invoice after it was issued, which is zero when nothing."""
    row: sqlite3.Row | None = tx.query_one(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM invoice_fee WHERE invoice_id = ?",
        (invoice_id,),
    )
    return Money(0 if row is None else int(row["total"]))


@dataclass(slots=True)
class Totals:
    """Amounts for one bill or a group. Hold credits separately across bills."""

    invoices: int = 0
    invoiced: Money = Money(0)
    paid: Money = Money(0)
    credited: Money = Money(0)
    written_off: Money = Money(0)
    adjustments: Money = Money(0)
    held_money: Money = Money(0)

    @property
    def before_payment(self) -> Money:
        return self.invoiced + self.adjustments - self.credited - self.written_off

    @property
    def open(self) -> Money:
        return self.before_payment - self.paid + self.held_money

    def add(self, bill: Totals) -> None:
        self.invoices += bill.invoices
        self.invoiced += bill.invoiced
        self.paid += bill.paid
        self.credited += bill.credited
        self.written_off += bill.written_off
        self.adjustments += bill.adjustments
        self.held_money += bill.held_money


def amounts(tx: Transaction, invoice: invoicing.Invoice) -> Totals:
    """The one balance used for billing, collections, statements and exports."""
    if invoice.voided_at is not None:
        return Totals()
    # A cancelled payment has already left active cash. Transfers have two legs.
    changes = tx.count(
        "SELECT COALESCE(SUM(cents),0) FROM action_entry "
        "WHERE invoice_id=? AND kind <> 'cancel-payment'",
        (invoice.id,),
    )
    result = Totals(
        invoices=1,
        invoiced=invoice.total,
        paid=paid_of(tx, invoice.id),
        credited=credited_of(tx, invoice.id),
        written_off=written_off_of(tx, invoice.id),
        adjustments=fees_of(tx, invoice.id) + Money(changes),
    )
    result.held_money = Money(max(0, result.paid.cents - result.before_payment.cents))
    return result


def outstanding_of(tx: Transaction, invoice_id: str) -> Money:
    return amounts(tx, invoicing.require(tx, invoice_id)).open


def before_payment(tx: Transaction, invoice: invoicing.Invoice) -> Money:
    return amounts(tx, invoice).before_payment


def held_of(tx: Transaction, invoice_id: str) -> Money:
    """A negative signed balance is money available to return or apply."""
    return amounts(tx, invoicing.require(tx, invoice_id)).held_money


@dataclass(frozen=True, slots=True)
class Taxable:
    net: Money
    tax: Money

    @property
    def gross(self) -> Money:
        return self.net + self.tax


def billed_net(tx: Transaction, invoice: invoicing.Invoice) -> Money:
    """Pre-tax value of the bill and later increases, before credit notes."""
    return invoice.subtotal + Money(
        tx.count(
            "SELECT COALESCE(SUM(amount_cents-tax_cents),0) FROM invoice_action "
            "WHERE kind='debit' AND invoice_id=?",
            (invoice.id,),
        )
    )


def billed_gross(tx: Transaction, invoice: invoicing.Invoice) -> Money:
    """Value including tax, before credit notes."""
    return invoice.total + Money(
        tx.count(
            "SELECT COALESCE(SUM(amount_cents),0) FROM invoice_action "
            "WHERE kind='debit' AND invoice_id=?",
            (invoice.id,),
        )
    )


def service(tx: Transaction, invoice: invoicing.Invoice) -> Taxable:
    """Remaining taxable service. Cash, write-offs and late fees do not change tax."""
    row = tx.query_one(
        """
        SELECT COALESCE(SUM(gross-tax),0) AS net,COALESCE(SUM(tax),0) AS tax FROM (
        SELECT amount_cents AS gross,tax_cents AS tax FROM invoice_action
        WHERE kind='debit' AND invoice_id=?
        UNION ALL SELECT -amount_cents,-tax_cents FROM invoice_credit WHERE invoice_id=?)
    """,
        (invoice.id, invoice.id),
    )
    if row is None:
        return Taxable(invoice.subtotal, invoice.tax)
    return Taxable(
        Money(invoice.subtotal.cents + int(row["net"])), Money(invoice.tax.cents + int(row["tax"]))
    )


def taxable(tx: Transaction, invoice: invoicing.Invoice) -> Taxable:
    """Taxed extras carry their own tax, independent of service corrections."""
    base = service(tx, invoice)
    row = tx.query_one(
        """SELECT COALESCE(SUM(amount_cents-tax_cents),0) AS net,COALESCE(SUM(tax_cents),0) AS tax
        FROM invoice_fee WHERE taxable=1 AND invoice_id=?""",
        (invoice.id,),
    )
    if row is None:
        return base
    return Taxable(base.net + Money(row["net"]), base.tax + Money(row["tax"]))
