"""Partners on the books that nothing has happened to: never ordered, never billed, never paid.

A partner record is cheap to create and never removed. A customer added for a quote that came to
nothing, a supplier typed in by mistake, a duplicate under a second code - they sit in every list
and every dropdown, and the person choosing a customer at the counter reads past them each time.

So this dates the last thing that happened to each partner: an order placed, a bill issued, money
received. A partner with none of the three is a record nobody has used, and the page states that
plainly rather than deciding to delete anything - removing a record is a decision about the books.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store import invoicing, orders, partners, payments, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class IdlePartner:
    """One partner and whether anything has ever happened with them."""

    code: str
    name: str
    roles: list[str]
    created_on: date
    last_activity: date | None

    @property
    def idle(self) -> bool:
        """Whether nothing has ever happened with this partner."""
        return self.last_activity is None


def _activity(tx: Transaction) -> dict[str, date]:
    """The last day something happened per partner code, from the three records that count."""
    offset = warehouse.offset_hours(tx)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    latest: dict[str, date] = {}
    for order in orders.list_orders(tx, limit=MAX_ROWS):
        code = codes.get(order.customer_id)
        if code is not None:
            _keep(latest, code, day_of(order.created_at, offset_hours=offset))
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        code = invoice.customer_code
        if code:
            _keep(latest, code, invoice.period_end)
    for payment in payments.payments(tx, limit=MAX_ROWS):
        code = _customer_of_invoice(tx, payment.invoice_id)
        if code is not None:
            _keep(latest, code, day_of(payment.paid_at, offset_hours=offset))
    return latest


def _keep(latest: dict[str, date], code: str, day: date) -> None:
    """Keep the later of two days for one partner."""
    current = latest.get(code)
    if current is None or day > current:
        latest[code] = day


def _customer_of_invoice(tx: Transaction, invoice_id: str) -> str | None:
    """The customer code a bill was issued to."""
    row = tx.query_one(
        "SELECT partner.code AS code FROM invoice "
        "LEFT JOIN partner ON partner.id = invoice.customer_id WHERE invoice.id = ?",
        (invoice_id,),
    )
    if row is None or row["code"] is None:
        return None
    return str(row["code"])


def report(tx: Transaction) -> list[IdlePartner]:
    """Every partner with no activity at all, the oldest record first."""
    offset = warehouse.offset_hours(tx)
    activity = _activity(tx)
    found: list[IdlePartner] = []
    for partner in partners.list_partners(tx, limit=MAX_ROWS):
        if partner.has_role(PartnerRole.CUSTOMER) and partner.code in activity:
            continue
        found.append(
            IdlePartner(
                code=partner.code,
                name=partner.name,
                roles=[role.value for role in partner.roles],
                created_on=day_of(partner.created_at, offset_hours=offset),
                last_activity=activity.get(partner.code),
            )
        )
    return sorted(found, key=lambda row: (row.created_on, row.code))
