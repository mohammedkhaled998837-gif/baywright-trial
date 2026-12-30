"""
Partners: suppliers, customers and carriers.

Roles are stored as a JSON array so a partner can be both a supplier and a carrier without a
second table. Reads decode the array back into the enum, and a row holding a role this build
does not know is a storage error rather than a silently ignored value.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from typing import Final

from baywright.clock import Clock, from_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.spec.base import validate_spec
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.spec.partner import PartnerSpec
from baywright.store import audit, records, support

PARTNER_PREFIX: Final[str] = "prt"


@dataclass(frozen=True, slots=True)
class Partner:
    """A stored partner record."""

    id: str
    code: str
    name: str
    roles: tuple[PartnerRole, ...]
    email: str | None
    status: RecordStatus
    created_at: datetime
    updated_at: datetime
    payment_terms_days: int | None = None
    credit_limit: Money | None = None
    late_fee_basis_points: int | None = None
    late_fee_grace_days: int | None = None
    credit_hold_at: datetime | None = None
    credit_hold_reason: str | None = None
    credit_hold_review_on: date | None = None
    phone: str | None = None

    def has_role(self, role: PartnerRole) -> bool:
        """Whether this partner plays a given role."""
        return role in self.roles


def _terms_of(row: sqlite3.Row) -> int | None:
    """The terms a row carries, which older queries may not select at all."""
    columns = row.keys()
    if "payment_terms_days" not in columns or row["payment_terms_days"] is None:
        return None
    return int(row["payment_terms_days"])


def _limit_of(row: sqlite3.Row) -> Money | None:
    """The credit limit a row carries, which older queries may not select at all."""
    columns = row.keys()
    if "credit_limit_cents" not in columns or row["credit_limit_cents"] is None:
        return None
    return Money(int(row["credit_limit_cents"]))


def _policy_of(row: sqlite3.Row) -> tuple[int | None, int | None]:
    """The late-fee policy a row carries, which older queries may not select at all."""
    columns = row.keys()
    if "late_fee_basis_points" not in columns or row["late_fee_basis_points"] is None:
        return None, None
    grace = row["late_fee_grace_days"] if "late_fee_grace_days" in columns else None
    return int(row["late_fee_basis_points"]), None if grace is None else int(grace)


def _hold_of(row: sqlite3.Row) -> tuple[datetime | None, str | None, date | None]:
    """The hold a row carries, which older queries may not select at all."""
    columns = row.keys()
    if "credit_hold_at" not in columns or row["credit_hold_at"] is None:
        return None, None, None
    reason = row["credit_hold_reason"] if "credit_hold_reason" in columns else None
    review = row["credit_hold_review_on"] if "credit_hold_review_on" in columns else None
    return (
        from_text(str(row["credit_hold_at"])),
        support.text_or_none(reason),
        None if review is None else date.fromisoformat(str(review)),
    )


def _phone_of(row: sqlite3.Row) -> str | None:
    """The number a row carries, which older queries may not select at all."""
    if "phone" not in row.keys():  # noqa: SIM118 - a sqlite3.Row tests keys, not membership
        return None
    return support.text_or_none(row["phone"])


def _to_partner(row: sqlite3.Row) -> Partner:
    roles = tuple(PartnerRole(str(role)) for role in json.loads(str(row["roles"])))
    return Partner(
        id=str(row["id"]),
        code=str(row["code"]),
        name=str(row["name"]),
        roles=roles,
        email=support.text_or_none(row["email"]),
        status=RecordStatus(str(row["status"])),
        phone=_phone_of(row),
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
        payment_terms_days=_terms_of(row),
        credit_limit=_limit_of(row),
        late_fee_basis_points=_policy_of(row)[0],
        late_fee_grace_days=_policy_of(row)[1],
        credit_hold_at=_hold_of(row)[0],
        credit_hold_reason=_hold_of(row)[1],
        credit_hold_review_on=_hold_of(row)[2],
    )


def require_role(tx: Transaction, *, partner_id: str, role: PartnerRole, purpose: str) -> Partner:
    """A partner that plays a role, refusing one that does not.

    A receipt names a supplier, an order or a bill a customer. Each writer carried its own copy of
    that check, which is how a path ends up without one. The rule lives here, so the receipt, order,
    bill, lot and correction paths refuse alike, and the caller supplies the sentence naming the
    document being written.
    """
    found = require(tx, partner_id)
    if found.has_role(role):
        return found
    raise ConflictError(
        f"that partner is not a {role.value}",
        code=found.code,
        roles=[role.value for role in found.roles],
        purpose=purpose,
    )


def create(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, spec: PartnerSpec
) -> Partner:
    """Register a partner, refusing a code that is already taken."""
    support.require_unique(tx, table="partner", column="code", value=spec.code, field="code")
    partner_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="partner",
        prefix=PARTNER_PREFIX,
        values={
            "code": spec.code,
            "name": spec.name,
            "roles": json.dumps([role.value for role in spec.roles]),
            "email": spec.email,
            "status": spec.status.value,
        },
        detail={"code": spec.code, "roles": [role.value for role in spec.roles]},
    )
    return require(tx, partner_id)


_RECORDS = records.CodeStore(table="partner", entity="partner", mapper=_to_partner)


def get(tx: Transaction, partner_id: str) -> Partner | None:
    """The partner with this identifier, or ``None``."""
    return _RECORDS.get(tx, partner_id)


def require(tx: Transaction, partner_id: str) -> Partner:
    """The partner with this identifier, or a typed not-found error."""
    return _RECORDS.require(tx, partner_id)


def find_by_code(tx: Transaction, code: str) -> Partner | None:
    """The partner with this code, case-insensitive, or ``None``."""
    return _RECORDS.find_by_code(tx, code)


def require_by_code(tx: Transaction, code: str) -> Partner:
    """The partner with this code, or a typed not-found error."""
    return _RECORDS.require_by_code(tx, code)


def list_partners(
    tx: Transaction,
    *,
    role: PartnerRole | None = None,
    status: RecordStatus | None = None,
    limit: int | None = None,
) -> list[Partner]:
    """Partners ordered by code, optionally filtered by role and status."""
    support.check_page_size(limit)
    statement = (
        "SELECT * FROM partner "
        "WHERE (? IS NULL OR status = ?) "
        "AND (? IS NULL OR EXISTS ("
        "  SELECT 1 FROM json_each(partner.roles) WHERE json_each.value = ?"
        ")) "
        "ORDER BY code LIMIT ?"
    )
    parameters = (
        support.enum_value(status),
        support.enum_value(status),
        support.enum_value(role),
        support.enum_value(role),
    )
    return [_to_partner(row) for row in tx.query_page(statement, parameters, limit=limit)]


set_status = _RECORDS.set_status
"""Block or re-activate a partner, recording the previous status."""


def set_roles(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    roles: tuple[PartnerRole, ...],
) -> Partner:
    """Replace a partner's roles, keeping at least one."""
    current = require(tx, partner_id)
    spec = validate_spec(
        PartnerSpec,
        code=current.code,
        name=current.name,
        roles=roles,
        email=current.email,
        status=current.status,
    )
    encoded = json.dumps([role.value for role in spec.roles])
    support.set_column(
        tx,
        table="partner",
        identifier=partner_id,
        column="roles",
        value=encoded,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="partner.roles",
        entity="partner",
        entity_id=partner_id,
        detail={
            "from": [role.value for role in current.roles],
            "to": [role.value for role in spec.roles],
        },
    )
    return require(tx, partner_id)


def codes_by_id(tx: Transaction, *, limit: int | None = None) -> dict[str, str]:
    """Every partner's code by identifier, for a listing that prints codes."""
    return {partner.id: partner.code for partner in list_partners(tx, limit=limit)}


def set_terms(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    days: int,
) -> Partner:
    """Record how long this customer has to pay, in days from the day of the bill.

    The terms are a property of the customer, not of one invoice: a business agrees thirty
    days with a partner once and every bill inherits it. Zero is allowed and means the
    bill is due on the day it is issued.
    """
    if days < 0:
        raise ConflictError("payment terms cannot be negative", days=days)
    current = require(tx, partner_id)
    moment = to_text(clock.now())
    support.set_column(
        tx,
        table="partner",
        identifier=current.id,
        column="payment_terms_days",
        value=days,
        updated_at=moment,
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="terms",
        entity="partner",
        entity_id=current.id,
        detail={"code": current.code, "days": days},
    )
    return require(tx, partner_id)


def rename(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, partner_id: str, name: str
) -> Partner:
    """Correct the name of a partner, keeping what it used to be called on the record.

    Customers rename themselves - a cafe becomes a restaurant, a company adds a word - and a
    record that still carries the old name is the one that gets read aloud on the phone. The
    code is left alone: it is what the bills and the statements quote.
    """
    text = name.strip()
    if not text:
        raise ConflictError("a partner needs a name", partner_id=partner_id)
    current = require(tx, partner_id)
    if current.name == text:
        return current
    support.set_column(
        tx,
        table="partner",
        identifier=current.id,
        column="name",
        value=text,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="renamed",
        entity="partner",
        entity_id=current.id,
        detail={"code": current.code, "from": current.name, "to": text},
    )
    return require(tx, partner_id)


def set_hold(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    reason: str,
    review_on: date | None = None,
) -> Partner:
    """Stop new orders from this customer until somebody releases the hold.

    The reason is required: a hold is a decision about a relationship, and the person who
    picks up the phone next needs to know what was decided and why. Holding a partner who
    is already held rewrites the reason and the date, because the latest decision is the one
    that stands.
    """
    text = reason.strip()
    if not text:
        raise ConflictError("a hold needs a reason the next person can read")
    current = require(tx, partner_id)
    support.set_column(
        tx,
        table="partner",
        identifier=current.id,
        column="credit_hold_at",
        value=to_text(clock.now()),
        updated_at=to_text(clock.now()),
    )
    support.set_column(
        tx,
        table="partner",
        identifier=current.id,
        column="credit_hold_reason",
        value=text,
        updated_at=to_text(clock.now()),
    )
    support.set_column(
        tx,
        table="partner",
        identifier=current.id,
        column="credit_hold_review_on",
        value=None if review_on is None else review_on.isoformat(),
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="credit-hold",
        entity="partner",
        entity_id=current.id,
        detail={
            "code": current.code,
            "reason": text,
            "review_on": None if review_on is None else review_on.isoformat(),
        },
    )
    return require(tx, partner_id)


def release_hold(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, partner_id: str
) -> Partner:
    """Lift a hold, so new orders are taken from this customer again.

    Releasing a partner who is not held is not an error: the outcome the caller asked for -
    no hold - is already true, and refusing would only make a batch script fail on the rows
    that needed nothing.
    """
    current = require(tx, partner_id)
    if current.credit_hold_at is None:
        return current
    for column in ("credit_hold_at", "credit_hold_reason", "credit_hold_review_on"):
        support.set_column(
            tx,
            table="partner",
            identifier=current.id,
            column=column,
            value=None,
            updated_at=to_text(clock.now()),
        )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="credit-hold-released",
        entity="partner",
        entity_id=current.id,
        detail={"code": current.code, "reason": current.credit_hold_reason},
    )
    return require(tx, partner_id)


def set_credit_limit(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    limit: Money | None,
) -> Partner:
    """Record how much this customer may owe at once, or clear the limit.

    ``None`` clears it: a limit nobody agreed is not zero, and treating it as zero would
    block every order from a customer who has simply never been assessed. A negative
    limit is refused, because it would mean the customer owes money before buying.
    """
    if limit is not None and limit.cents < 0:
        raise ConflictError("a credit limit cannot be negative", cents=limit.cents)
    current = require(tx, partner_id)
    support.set_column(
        tx,
        table="partner",
        identifier=current.id,
        column="credit_limit_cents",
        value=None if limit is None else limit.cents,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="credit-limit",
        entity="partner",
        entity_id=current.id,
        detail={"code": current.code, "cents": None if limit is None else limit.cents},
    )
    return require(tx, partner_id)


def set_late_fee(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    rate_basis_points: int | None,
    grace_days: int | None = None,
) -> Partner:
    """Record the late-fee rate this customer was given, or clear it.

    ``None`` clears both the rate and the grace period: a policy removed is removed, not
    left half there with a grace period and no rate. A rate of nothing is refused - a
    policy that charges nothing is a policy nobody agreed, and the way to say "no late
    fees" is to clear it.
    """
    if rate_basis_points is not None:
        if rate_basis_points <= 0:
            raise ConflictError(
                "a late-fee rate has to be more than nothing", basis_points=rate_basis_points
            )
        if rate_basis_points > 10_000:
            raise ConflictError(
                "a late-fee rate of more than 100% a month is not a rate anybody agreed",
                basis_points=rate_basis_points,
            )
    if grace_days is not None and grace_days < 0:
        raise ConflictError("the grace period cannot be negative", grace_days=grace_days)
    current = require(tx, partner_id)
    moment = to_text(clock.now())
    for column, value in (
        ("late_fee_basis_points", rate_basis_points),
        ("late_fee_grace_days", None if rate_basis_points is None else (grace_days or 0)),
    ):
        support.set_column(
            tx,
            table="partner",
            identifier=current.id,
            column=column,
            value=value,
            updated_at=moment,
        )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="late-fee",
        entity="partner",
        entity_id=current.id,
        detail={
            "code": current.code,
            "basis_points": rate_basis_points,
            "grace_days": grace_days,
        },
    )
    return require(tx, partner_id)
