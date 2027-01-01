"""Money added to a bill after it was issued: late fees and agreed extra charges.

An invoice is issued once and never edited, so a charge that turns up later cannot be a
line on it. It is its own dated row with the reason kept, and it adds to what the bill
owes - which is why the balance module is the only place that knows how to add it up.

A fee is refused on a void bill, because a bill issued in error owes nothing, and on an
amount that is not positive, because a "fee" of nothing is a row that makes the chase look
busier than it is. A fee dated before the bill was issued is refused too: the charge would
be answering something that had not happened yet.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import Clock, day_of, from_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money, Rounding
from baywright.store import invoicing, support, warehouse

FEE_PREFIX: Final[str] = "ivf"


@dataclass(frozen=True, slots=True)
class Fee:
    """One charge added to one invoice after it was issued."""

    id: str
    invoice_id: str
    invoice_number: str
    amount: Money
    currency: str
    reason: str
    charged_on: date
    taxable: bool = False
    tax: Money = Money(0)

    @property
    def net(self) -> Money:
        return self.amount - self.tax


def _to_fee(row: sqlite3.Row) -> Fee:
    return Fee(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        invoice_number=str(row["number"]),
        amount=Money(int(row["amount_cents"])),
        currency=str(row["currency"]),
        reason=str(row["reason"]),
        charged_on=date.fromisoformat(str(row["charged_on"])),
        taxable=bool(row["taxable"]),
        tax=Money(row["tax_cents"]),
    )


def charge(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    amount: Money,
    reason: str,
    charged_on: date | None = None,
    taxable: bool = False,
) -> Fee:
    """Add a charge to an invoice, dated and with its reason kept."""
    if amount.cents <= 0:
        raise ConflictError("a fee has to be more than nothing", cents=amount.cents)
    if not reason.strip():
        raise ConflictError("a fee needs a reason somebody can read back", number=number)
    invoice = invoicing.require_by_number(tx, number)
    if invoice.voided_at is not None:
        raise ConflictError("this invoice is void: nothing can be added to it", number=number)
    offset = warehouse.offset_hours(tx)
    issued_on = day_of(from_text(invoice.issued_at), offset_hours=offset)
    day = day_of(
        from_text(support.stamp_on(clock, charged_on, field="charged-on", offset_hours=offset)),
        offset_hours=offset,
    )
    if day < issued_on:
        raise ConflictError(
            "a fee cannot be charged before the bill was issued",
            number=number,
            charged_on=day.isoformat(),
            issued_on=issued_on.isoformat(),
        )
    tax = (
        amount.scaled(invoice.tax_basis_points, 10000, rounding=Rounding.HALF_UP)
        if taxable
        else Money(0)
    )
    fee_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="invoice_fee",
        prefix=FEE_PREFIX,
        values={
            "invoice_id": invoice.id,
            "amount_cents": (amount + tax).cents,
            "taxable": int(taxable),
            "tax_cents": tax.cents,
            "currency": invoice.currency,
            "reason": reason.strip(),
            "charged_on": day.isoformat(),
        },
        detail={
            "number": number,
            "cents": (amount + tax).cents,
            "tax_cents": tax.cents,
            "reason": reason.strip(),
        },
    )
    row = tx.query_one(
        "SELECT fee.*, invoice.number AS number FROM invoice_fee fee "
        "JOIN invoice ON invoice.id = fee.invoice_id WHERE fee.id = ?",
        (fee_id,),
    )
    if row is None:  # pragma: no cover - the row was just written
        raise ConflictError("the fee could not be read back", number=number)
    return _to_fee(row)


def fees(
    tx: Transaction, *, number: str | None = None, limit: int | None = None, live_only: bool = False
) -> list[Fee]:
    """Fees newest first, optionally for one invoice."""
    support.check_page_size(limit)
    rows = tx.query_page(
        "SELECT fee.*, invoice.number AS number FROM invoice_fee fee "
        "JOIN invoice ON invoice.id = fee.invoice_id "
        "WHERE (NOT ? OR invoice.voided_at IS NULL) AND (? IS NULL OR invoice.number = ?) "
        "ORDER BY fee.charged_on DESC, fee.id LIMIT ?",
        (
            live_only,
            number,
            number,
        ),
        limit=limit,
    )
    return [_to_fee(row) for row in rows]


@dataclass(frozen=True, slots=True)
class CustomerFees:
    """What one customer was charged after issue, and how many charges it took."""

    customer: str
    charges: int
    reversals: int
    amount: Money


def by_customer(tx: Transaction, *, limit: int | None = None) -> list[CustomerFees]:
    """Every customer with charges added after issue, the most charged first.

    A charge after issue is the warehouse's own correction landing on the customer's bill,
    and a customer who collects them is usually a customer whose paperwork disagrees with the
    goods - a useful thing to see by name rather than invoice by invoice. Reversals are
    counted apart and netted off, because a charge that was taken back is not a charge the
    customer kept, and a total that ignored them would overstate the bill.
    """
    rows = tx.query_page(
        "SELECT COALESCE(partner.code, '') AS customer, fee.amount_cents AS cents, "
        "fee.reason AS reason FROM invoice_fee fee "
        "JOIN invoice ON invoice.id = fee.invoice_id "
        "LEFT JOIN partner ON partner.id = invoice.customer_id "
        "WHERE invoice.voided_at IS NULL ORDER BY fee.charged_on DESC, fee.id LIMIT ?",
        (),
        limit=limit,
    )
    totals: dict[str, dict[str, int]] = {}
    for row in rows:
        code = str(row["customer"])
        bucket = totals.setdefault(code, {"charges": 0, "reversals": 0, "cents": 0})
        reason = str(row["reason"])
        bucket["cents"] += int(row["cents"])
        if reason.startswith("reversal:"):
            bucket["reversals"] += 1
        else:
            bucket["charges"] += 1
    return sorted(
        [
            CustomerFees(
                customer=code,
                charges=bucket["charges"],
                reversals=bucket["reversals"],
                amount=Money(bucket["cents"]),
            )
            for code, bucket in totals.items()
        ],
        key=lambda entry: (-entry.amount.cents, entry.customer),
    )


def _reversal_tax(
    tx: Transaction, invoice_id: str, day: date, net: Money, taxable: bool | None
) -> tuple[bool, Money]:
    """Do not consume fees already reversed on a later day."""
    rows = tx.query_all(
        """WITH fees AS (
          SELECT taxable,amount_cents,tax_cents,charged_on FROM invoice_fee WHERE invoice_id=?
          UNION ALL SELECT 0,0,0,? UNION ALL SELECT 1,0,0,?
        ), running AS (
          SELECT taxable, SUM(SUM(amount_cents-tax_cents)) OVER w AS net,
            SUM(SUM(tax_cents)) OVER w AS tax
          FROM fees
          GROUP BY taxable, MAX(charged_on,?)
          WINDOW w AS (PARTITION BY taxable ORDER BY MAX(charged_on,?))
        )
        SELECT taxable, MIN(net) AS net, MIN(tax) AS tax FROM running GROUP BY taxable""",
        (invoice_id,) + (day.isoformat(),) * 4,
    )
    pools = {
        bool(row["taxable"]): (int(row["net"]), int(row["tax"])) for row in rows if row["net"] > 0
    }
    if taxable is None:
        if len(pools) > 1:
            raise ConflictError("choose --taxed or --untaxed to take back the right fee")
        taxable = next(iter(pools), False)
    remaining, tax = pools.get(taxable, (0, 0))
    if net.cents > remaining:
        raise ConflictError(
            f"only {Money(remaining).format()} has been charged to this invoice "
            "and is still available for this reversal"
        )
    return taxable, Money(tax).scaled(net.cents, remaining, rounding=Rounding.HALF_UP)


def reverse(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    amount: Money,
    reason: str,
    reversed_on: date | None = None,
    taxable: bool | None = None,
) -> Fee:
    """Take a charge back off a bill, as its own dated row with the reason kept.

    A fee that was charged in error is not deleted: the books are a record of what
    happened, and "charged, then taken back, because" is the truth of it. The reversal is
    a negative row in the same table, which is why the balance needs no special case and
    the statement shows both lines.

    Taking back more than was charged is refused. That is not a reversal, it is a credit
    against the bill itself, and it has its own command with its own reason.
    """
    if amount.cents <= 0:
        raise ConflictError("a reversal has to be more than nothing", cents=amount.cents)
    if not reason.strip():
        raise ConflictError("a reversal needs a reason somebody can read back", number=number)
    invoice = invoicing.require_live(tx, number, purpose="nothing can be taken off it")
    offset = warehouse.offset_hours(tx)
    issued_on = day_of(from_text(invoice.issued_at), offset_hours=offset)
    day = day_of(
        from_text(support.stamp_on(clock, reversed_on, field="reversed-on", offset_hours=offset)),
        offset_hours=offset,
    )
    if day < issued_on:
        raise ConflictError(
            "a reversal cannot come before the bill was issued",
            number=number,
            reversed_on=day.isoformat(),
        )
    taxable, tax = _reversal_tax(tx, invoice.id, day, amount, taxable)
    fee_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="invoice_fee",
        prefix=FEE_PREFIX,
        values={
            "invoice_id": invoice.id,
            "amount_cents": -(amount + tax).cents,
            "taxable": int(taxable),
            "tax_cents": -tax.cents,
            "currency": invoice.currency,
            "reason": f"reversal: {reason.strip()}",
            "charged_on": day.isoformat(),
        },
        detail={
            "number": number,
            "cents": -(amount + tax).cents,
            "tax_cents": -tax.cents,
            "reason": reason.strip(),
        },
    )
    row = tx.query_one(
        "SELECT fee.*, invoice.number AS number FROM invoice_fee fee "
        "JOIN invoice ON invoice.id = fee.invoice_id WHERE fee.id = ?",
        (fee_id,),
    )
    if row is None:  # pragma: no cover - the row was just written
        raise ConflictError("the reversal could not be read back", number=number)
    return _to_fee(row)


def charged_for(tx: Transaction, *, customer: str) -> Money:
    """What has been charged to this customer's bills after issue, net of reversals."""
    row = tx.query_one(
        "SELECT COALESCE(SUM(fee.amount_cents), 0) AS total FROM invoice_fee fee "
        "JOIN invoice ON invoice.id = fee.invoice_id "
        "JOIN partner ON partner.id = invoice.customer_id "
        "WHERE partner.code = ? AND invoice.voided_at IS NULL",
        (customer,),
    )
    return Money(0 if row is None else int(row["total"]))
