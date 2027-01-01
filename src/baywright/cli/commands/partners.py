"""Commands for partners: suppliers, customers and carriers."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.context import AppContext
from baywright.cli.options import LIMIT_OPTION
from baywright.cli.render import (
    emit_json,
    emit_line,
    emit_outcome,
    emit_record,
    emit_records,
    render_table,
)
from baywright.cli.render.master_records import PARTNER_HEADERS, partner_dict, partner_row
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.iofiles import write_text
from baywright.money import Money
from baywright.spec.base import validate_spec
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.spec.partner import PartnerSpec
from baywright.store import audit as audit_store
from baywright.store import balances, credit_file, exposure
from baywright.store import calls as calls_store
from baywright.store import disputes as disputes_store
from baywright.store import fees as fees_store
from baywright.store import partners as partner_store
from baywright.store import payments as payments_store
from baywright.store import promises as promises_store

ROLE_CHOICES = [role.value for role in PartnerRole]


@click.group("partner")
def partner_group() -> None:
    """Suppliers, customers and carriers."""


@partner_group.command("add")
@click.option("--code", required=True, help="Partner code, unique.")
@click.option("--name", required=True, help="Trading name.")
@click.option(
    "--role",
    "roles",
    type=click.Choice(ROLE_CHOICES),
    multiple=True,
    required=True,
    help="Repeat for a partner that plays several roles.",
)
@click.option("--email", default=None, help="Contact address.")
@click.pass_obj
def partner_add(
    app: AppContext, code: str, name: str, roles: tuple[str, ...], email: str | None
) -> int:
    """Register a partner."""
    spec = validate_spec(PartnerSpec, code=code, name=name, roles=roles, email=email)
    partner = app.write(partner_store.create, spec=spec)
    if app.json_output:
        emit_json(partner_dict(partner))
    else:
        roles_text = ", ".join(role.value for role in partner.roles)
        emit_line(f"partner {partner.code} created ({partner.name}, roles {roles_text})")
    return 0


@partner_group.command("list")
@click.option("--role", type=click.Choice(ROLE_CHOICES), default=None)
@click.option("--status", type=click.Choice([s.value for s in RecordStatus]), default=None)
@LIMIT_OPTION
@click.pass_obj
def partner_list(app: AppContext, role: str | None, status: str | None, limit: int) -> int:
    """List partners by code, optionally filtered by role."""
    database = app.require_database()
    found = partner_store.list_partners(
        database.read(),
        role=None if role is None else PartnerRole(role),
        status=None if status is None else RecordStatus(status),
        limit=limit,
    )
    emit_records(
        app,
        found,
        key="partners",
        headers=PARTNER_HEADERS,
        row=partner_row,
        as_dict=partner_dict,
        empty="no partners",
    )
    return 0


@partner_group.command("terms")
@click.argument("code")
@click.option("--days", type=int, required=True, help="Days the customer has to pay.")
@click.pass_obj
def partner_terms(app: AppContext, code: str, days: int) -> int:
    """Record how long this customer has to pay."""
    found = app.write(_set_terms, code=code, days=days)
    emit_outcome(
        app,
        found,
        message=f"{found.code} has {days} days to pay; every bill from now on falls due then",
        as_dict=partner_dict,
    )
    return 0


@partner_group.command("credit-limit")
@click.argument("code")
@click.option(
    "--amount",
    "amount_text",
    default=None,
    help="Most this customer may owe at once, for example 5000.00.",
)
@click.option("--clear", "clear", is_flag=True, help="Remove the limit: nobody assessed them.")
@click.option(
    "--suggest",
    "suggest",
    is_flag=True,
    help="Work a limit out from what this customer is billed, without recording it.",
)
@click.pass_obj
def partner_credit_limit(
    app: AppContext, code: str, amount_text: str | None, clear: bool, suggest: bool
) -> int:
    """Record how much this customer may owe at once, or clear the limit."""
    if sum([amount_text is not None, clear, suggest]) > 1:
        raise click.UsageError("give one of --amount, --clear or --suggest")
    if suggest:
        return _suggest_limit(app, code)
    if amount_text is None and not clear:
        return _show_credit_limit(app, code)
    limit = None if amount_text is None else Money.parse(amount_text, field="amount")
    found = app.write(_set_credit_limit, code=code, limit=limit)
    if app.json_output:
        emit_json(partner_dict(found))
        return 0
    if found.credit_limit is None:
        emit_line(f"{found.code} has no credit limit recorded")
        return 0
    emit_line(f"{found.code} may owe up to {found.credit_limit.format()} at once")
    return 0


def _suggest_limit(app: AppContext, code: str) -> int:
    """Print the limit the customer's own billing supports, writing nothing."""
    day = app.today()
    advice = app.read(exposure.suggest_limit, customer=code, as_of=day)
    if advice is None:
        emit_line(f"{code} has no bills in the window: there is nothing to base a limit on")
        return 0
    if app.json_output:
        emit_json(
            {
                "customer": advice.customer,
                "months": advice.months,
                "billed": advice.billed.format(),
                "monthly": advice.monthly.format(),
                "terms_days": advice.terms_days,
                "suggested": advice.suggested.format(),
            }
        )
        return 0
    emit_line(
        f"{advice.customer} was billed {advice.billed.format()} over {advice.months} months, "
        f"{advice.monthly.format()} a month"
    )
    emit_line(
        f"on {advice.terms_days}-day terms a limit of {advice.suggested.format()} would cover it"
    )
    return 0


def _show_credit_limit(app: AppContext, code: str) -> int:
    """Print the limit this customer has now, without changing it."""
    database = app.require_database()
    found = partner_store.require_by_code(database.read(), code)
    if app.json_output:
        emit_json(partner_dict(found))
        return 0
    if found.credit_limit is None:
        emit_line(f"{found.code} has no credit limit recorded")
        return 0
    emit_line(f"{found.code} may owe up to {found.credit_limit.format()} at once")
    return 0


@partner_group.command("credit-file")
@click.argument("code")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the file by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--save",
    "save_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Write the file here instead of printing it.",
)
@click.pass_obj
def partner_credit_file(
    app: AppContext, code: str, as_of: str | None, save_path: Path | None
) -> int:
    """One customer's credit file: the limit, the money, the promises and the bills."""
    day = app.today() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(credit_file.build, as_of=day, customer=code)
    written = credit_file.lines(found)
    if save_path is not None:
        write_text(save_path, "\n".join(written) + "\n")
        emit_line(f"wrote the credit file for {found.customer} to {save_path}")
        return 0
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "customer": found.customer,
                "name": found.name,
                "limit": None if found.limit is None else found.limit.format(),
                "open": found.open.format(),
                "headroom": None if found.headroom is None else found.headroom.format(),
                "over": found.over.format(),
                "held": found.held,
                "held_money": found.held_money.format(),
                "hold_reason": found.hold_reason,
                "review_on": None if found.review_on is None else found.review_on.isoformat(),
                "promises": {
                    "kept": found.promises_kept,
                    "broken": found.promises_broken,
                    "standing": found.promises_standing,
                },
                "disputes_open": found.disputes_open,
                "disputes_money": found.disputes_money.format(),
                "last_payment": (
                    None if found.last_payment is None else found.last_payment.isoformat()
                ),
                "bills": [
                    {
                        "invoice": bill.number,
                        "issued": bill.issued_on.isoformat(),
                        "due": None if bill.due_on is None else bill.due_on.isoformat(),
                        "outstanding": bill.outstanding.format(),
                        "days_late": bill.days_late,
                    }
                    for bill in found.bills
                ],
            }
        )
        return 0
    for line in written:
        emit_line(line)
    return 0


def _rename_partner(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, code: str, name: str
) -> partner_store.Partner:
    """Rename the partner with this code."""
    partner = partner_store.require_by_code(tx, code)
    return partner_store.rename(
        tx, ids=ids, clock=clock, actor=actor, partner_id=partner.id, name=name
    )


@partner_group.command("rename")
@click.argument("code")
@click.option("--name", "name", required=True, help="The name the record should carry.")
@click.pass_obj
def partner_rename(app: AppContext, code: str, name: str) -> int:
    """Correct a partner's name, keeping what it used to be called on the record."""
    found = app.write(_rename_partner, code=code, name=name)
    emit_outcome(
        app,
        found,
        message=f"{found.code} is now called {found.name}",
        as_dict=partner_dict,
    )
    return 0


@partner_group.command("hold")
@click.argument("code")
@click.option(
    "--reason",
    "reason",
    required=True,
    help="Why the customer is stopped, in words the next person can act on.",
)
@click.option(
    "--review-on",
    "review_on",
    default=None,
    help="Day somebody should look at this hold again, YYYY-MM-DD.",
)
@click.pass_obj
def partner_hold(app: AppContext, code: str, reason: str, review_on: str | None) -> int:
    """Stop new orders from this customer until somebody lifts the hold."""
    found = app.write(
        _set_hold,
        code=code,
        reason=reason,
        review_on=None if review_on is None else day_from_text(review_on, field="review-on"),
    )
    emit_outcome(
        app,
        found,
        message=f"{found.code} is on credit hold: {found.credit_hold_reason}",
        as_dict=partner_dict,
    )
    return 0


@partner_group.command("release")
@click.argument("code")
@click.pass_obj
def partner_release(app: AppContext, code: str) -> int:
    """Lift a hold, so new orders are taken from this customer again."""
    found = app.write(_release_hold, code=code)
    emit_outcome(
        app,
        found,
        message=f"{found.code} is no longer on hold; orders are taken again",
        as_dict=partner_dict,
    )
    return 0


@partner_group.command("late-fee")
@click.argument("code")
@click.option("--rate", "rate_text", default=None, help="Percent a month, for example 1.50.")
@click.option("--grace", "grace_days", type=int, default=None, help="Days past due before a fee.")
@click.option("--clear", "clear", is_flag=True, help="Remove the policy: no late fees.")
@click.pass_obj
def partner_late_fee(
    app: AppContext, code: str, rate_text: str | None, grace_days: int | None, clear: bool
) -> int:
    """Record the late-fee rate this customer was given, or clear it."""
    if rate_text is not None and clear:
        raise click.UsageError("give --rate or --clear, not both")
    if rate_text is None and not clear:
        return _show_late_fee(app, code)
    rate = None if rate_text is None else Money.parse(rate_text, field="rate").cents
    found = app.write(_set_late_fee, code=code, rate_basis_points=rate, grace_days=grace_days)
    if app.json_output:
        emit_json(partner_dict(found))
        return 0
    if found.late_fee_basis_points is None:
        emit_line(f"{found.code} has no late-fee policy: no fee is charged for lateness")
        return 0
    emit_line(
        f"{found.code} pays {found.late_fee_basis_points / 100:.2f}% a month on a late bill "
        f"after {found.late_fee_grace_days or 0} days"
    )
    return 0


def _show_late_fee(app: AppContext, code: str) -> int:
    """Print the late-fee policy this customer has now, without changing it."""
    database = app.require_database()
    found = partner_store.require_by_code(database.read(), code)
    if app.json_output:
        emit_json(partner_dict(found))
        return 0
    if found.late_fee_basis_points is None:
        emit_line(f"{found.code} has no late-fee policy: no fee is charged for lateness")
        return 0
    emit_line(
        f"{found.code} pays {found.late_fee_basis_points / 100:.2f}% a month on a late bill "
        f"after {found.late_fee_grace_days or 0} days"
    )
    return 0


def _set_late_fee(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    code: str,
    rate_basis_points: int | None,
    grace_days: int | None,
) -> partner_store.Partner:
    """Set the late-fee policy on the partner with this code."""
    partner = partner_store.require_by_code(tx, code)
    return partner_store.set_late_fee(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        partner_id=partner.id,
        rate_basis_points=rate_basis_points,
        grace_days=grace_days,
    )


def _set_credit_limit(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, code: str, limit: Money | None
) -> partner_store.Partner:
    """Set the credit limit on the partner with this code."""
    partner = partner_store.require_by_code(tx, code)
    return partner_store.set_credit_limit(
        tx, ids=ids, clock=clock, actor=actor, partner_id=partner.id, limit=limit
    )


def _set_hold(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    code: str,
    reason: str,
    review_on: date | None = None,
) -> partner_store.Partner:
    """Put the hold on the partner with this code."""
    partner = partner_store.require_by_code(tx, code)
    return partner_store.set_hold(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        partner_id=partner.id,
        reason=reason,
        review_on=review_on,
    )


def _release_hold(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, code: str
) -> partner_store.Partner:
    """Lift the hold from the partner with this code."""
    partner = partner_store.require_by_code(tx, code)
    return partner_store.release_hold(tx, ids=ids, clock=clock, actor=actor, partner_id=partner.id)


def _set_terms(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, code: str, days: int
) -> partner_store.Partner:
    """Set the terms on the partner with this code."""
    partner = partner_store.require_by_code(tx, code)
    return partner_store.set_terms(
        tx, ids=ids, clock=clock, actor=actor, partner_id=partner.id, days=days
    )


@partner_group.command("show")
@click.argument("code")
@click.pass_obj
def partner_show(app: AppContext, code: str) -> int:
    """Show one partner by code, and what they owe when they are a customer."""
    database = app.require_database()
    found = partner_store.require_by_code(database.read(), code)
    account = None
    exposure_of = None
    if found.has_role(PartnerRole.CUSTOMER):
        account = next(
            (
                entry
                for entry in balances.by_customer(database.read())
                if entry.customer == found.code
            ),
            None,
        )
        exposure_of = exposure.hold_for(database.read(), customer=found.code)
        today = app.today()
        promises_of = promises_store.record_of(database.read(), as_of=today, customer=found.code)
        open_disputes = disputes_store.disputes(database.read(), as_of=today, customer=found.code)
        their_calls = calls_store.calls(database.read(), as_of=today, customer=found.code)
        charged = fees_store.charged_for(database.read(), customer=found.code)
        last_paid = payments_store.last_for_customer(database.read(), customer=found.code)
    if app.json_output:
        emit_json(
            {
                **partner_dict(found),
                "account": None
                if account is None
                else {
                    "invoices": account.invoices,
                    "invoiced": account.invoiced.format(),
                    "paid": account.paid.format(),
                    "credited": account.credited.format(),
                    "written_off": account.written_off.format(),
                    "open": account.open.format(),
                    "held_money": account.held_money.format(),
                    "adjustments": account.adjustments.format(),
                    "currency": account.currency,
                    "headroom": None
                    if exposure_of is None or exposure_of.headroom is None
                    else exposure_of.headroom.format(),
                    "over_limit": None if exposure_of is None else exposure_of.over_limit,
                    "disputes": len(open_disputes),
                    "calls": len(their_calls),
                    "charged": charged.format(),
                    "last_paid_on": None if last_paid is None else last_paid.isoformat(),
                    "promises": None
                    if promises_of is None
                    else {
                        "kept": promises_of.kept,
                        "broken": promises_of.broken,
                        "standing": promises_of.standing,
                    },
                },
            }
        )
        return 0
    emit_record(app, found, headers=PARTNER_HEADERS, row=partner_row, as_dict=partner_dict)
    if account is None:
        return 0
    emit_line(
        f"{account.invoices} invoices, {account.invoiced.format()} invoiced, "
        f"{account.open.format()} {account.currency} open"
    )
    if account.held_money.cents:
        emit_line(f"held money {account.held_money.format()}")
    if promises_of is not None:
        emit_line(
            f"promises: {promises_of.kept} kept, {promises_of.broken} broken, "
            f"{promises_of.standing} standing"
        )
    if open_disputes:
        held = sum(entry.open.cents for entry in open_disputes)
        emit_line(f"disputes: {len(open_disputes)} open, {Money(held).format()} held")
    if their_calls:
        emit_line(f"calls: {len(their_calls)} to make")
    if charged.cents:
        emit_line(f"charged after issue: {charged.format()}")
    if last_paid is not None:
        emit_line(f"last payment: {last_paid.isoformat()}")
    if exposure_of is not None and exposure_of.limit is not None:
        where = "over the limit" if exposure_of.over_limit else "inside the limit"
        headroom = "" if exposure_of.headroom is None else exposure_of.headroom.format()
        emit_line(f"{where} of {exposure_of.limit.format()}, {headroom} of headroom left")
    return 0


@partner_group.command("history")
@click.argument("code")
@LIMIT_OPTION
@click.pass_obj
def partner_history(app: AppContext, code: str, limit: int) -> int:
    """Show what was changed on one partner, newest first, with who did it."""
    database = app.require_database()
    found = partner_store.require_by_code(database.read(), code)
    entries = audit_store.for_entity(
        database.read(), entity="partner", entity_id=found.id, limit=limit
    )
    if app.json_output:
        emit_json({"partner": found.code, "history": entries})
        return 0
    if not entries:
        emit_line(f"nothing has been changed on {found.code} since it was created")
        return 0
    rows = [
        [
            str(entry["occurred_at"]),
            str(entry["action"]),
            str(entry["actor"]),
            json.dumps(entry["detail"], sort_keys=True),
        ]
        for entry in entries
    ]
    emit_line(render_table(("WHEN", "ACTION", "ACTOR", "DETAIL"), rows))
    return 0
