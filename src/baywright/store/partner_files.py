"""Reading a customer's terms, limit or late-fee policy from a file, one row at a time.

These three things are agreed away from the system - in a meeting, in a contract, in an
email - and then somebody has to type them in. Typing twenty of them is where a code gets
mistyped and a limit lands on the wrong customer, so the file is judged line by line
before anything is written, and every line that cannot be applied is reported with its
number in the file the person actually has open.

A blank value clears the setting rather than setting it to zero: a limit of nothing and no
limit at all are different facts, and a file is the place that distinction gets lost.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock
from baywright.csvio import read_csv
from baywright.db.connection import Transaction
from baywright.errors import InputError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.store import partners

LIMIT_COLUMNS: Final[tuple[str, ...]] = ("code", "limit")
TERMS_COLUMNS: Final[tuple[str, ...]] = ("code", "days")
POLICY_COLUMNS: Final[tuple[str, ...]] = ("code", "rate", "grace")


@dataclass(frozen=True, slots=True)
class SettingRow:
    """One line of a settings file, judged against the partner records."""

    line: int
    code: str
    partner_id: str | None
    amount: Money | None
    rate_basis_points: int | None
    days: int | None
    grace_days: int | None
    problem: str | None

    @property
    def payable(self) -> bool:
        """Whether this line can be applied as it stands."""
        return self.problem is None


def _partner_for(tx: Transaction, code: str) -> partners.Partner | None:
    return partners.find_by_code(tx, code) if code else None


def _money_or_none(text: str) -> Money | None:
    try:
        return Money.parse(text.strip(), field="limit")
    except InputError:
        return None


def _int_or_none(text: str) -> int | None:
    try:
        return int(text.strip())
    except ValueError:
        return None


def _row(
    line: int,
    code: str,
    partner_id: str | None,
    *,
    amount: Money | None = None,
    rate: int | None = None,
    days: int | None = None,
    grace: int | None = None,
    problem: str | None = None,
) -> SettingRow:
    return SettingRow(
        line=line,
        code=code,
        partner_id=partner_id,
        amount=amount,
        rate_basis_points=rate,
        days=days,
        grace_days=grace,
        problem=problem,
    )


def plan_limits(tx: Transaction, *, text: str) -> list[SettingRow]:
    """Judge a file of credit limits: ``code,limit`` with a blank limit to clear it."""
    rows: list[SettingRow] = []
    for line, values in read_csv(text, LIMIT_COLUMNS, source="limits"):
        code = values["code"].strip()
        found = _partner_for(tx, code)
        if found is None:
            rows.append(_row(line, code, None, problem="no partner has that code"))
            continue
        raw = values["limit"].strip()
        if raw == "":
            rows.append(_row(line, code, found.id))
            continue
        amount = _money_or_none(raw)
        if amount is None or amount.cents < 0:
            rows.append(_row(line, code, found.id, problem="the limit is not an amount"))
            continue
        rows.append(_row(line, code, found.id, amount=amount))
    return rows


def plan_terms(tx: Transaction, *, text: str) -> list[SettingRow]:
    """Judge a file of payment terms: ``code,days`` with a blank day count to clear it."""
    rows: list[SettingRow] = []
    for line, values in read_csv(text, TERMS_COLUMNS, source="terms"):
        code = values["code"].strip()
        found = _partner_for(tx, code)
        if found is None:
            rows.append(_row(line, code, None, problem="no partner has that code"))
            continue
        raw = values["days"].strip()
        if raw == "":
            # Terms have no "clear" operation: a customer either has a day count or the
            # column was left empty by mistake, and saying so is better than writing zero.
            rows.append(_row(line, code, found.id, problem="no day count given"))
            continue
        days = _int_or_none(raw)
        if days is None or days < 0:
            rows.append(_row(line, code, found.id, problem="the days are not a number"))
            continue
        rows.append(_row(line, code, found.id, days=days))
    return rows


def plan_policies(tx: Transaction, *, text: str) -> list[SettingRow]:
    """Judge a file of late-fee policies: ``code,rate,grace`` with a blank rate to clear."""
    rows: list[SettingRow] = []
    for line, values in read_csv(text, POLICY_COLUMNS, source="policies"):
        code = values["code"].strip()
        found = _partner_for(tx, code)
        if found is None:
            rows.append(_row(line, code, None, problem="no partner has that code"))
            continue
        raw = values["rate"].strip()
        if raw == "":
            rows.append(_row(line, code, found.id))
            continue
        amount = _money_or_none(raw)
        grace = 0 if values["grace"].strip() == "" else _int_or_none(values["grace"])
        if amount is None or amount.cents <= 0:
            rows.append(_row(line, code, found.id, problem="the rate is not a percentage"))
            continue
        if grace is None or grace < 0:
            rows.append(_row(line, code, found.id, problem="the grace is not a number of days"))
            continue
        rows.append(_row(line, code, found.id, rate=amount.cents, grace=grace))
    return rows


def apply(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    rows: Sequence[SettingRow],
    writer: Callable[..., partners.Partner],
) -> int:
    """Apply every clean row through the store call that owns that setting."""
    written = 0
    for row in rows:
        if not row.payable or not row.partner_id:
            continue
        writer(tx, ids=ids, clock=clock, actor=actor, partner_id=row.partner_id, row=row)
        written += 1
    return written
