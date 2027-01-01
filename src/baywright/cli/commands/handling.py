"""Commands for handling charges: the work of receiving and shipping, priced.

A handling tariff is dated like the storage tariff, and a run prices one period
from the documents the ledger already holds. Running the same period twice is
refused, and a document is billed once, so the bill can be traced to the receipt
or the shipment that caused it.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.money import Money
from baywright.spec.base import validate_spec
from baywright.spec.enums import HandlingKind
from baywright.spec.handling import HandlingRateSpec
from baywright.store import handling

KINDS = [kind.value for kind in HandlingKind]
MILLI = 1000


@click.group("handling")
def handling_group() -> None:
    """Handling charges: the work of receiving and shipping."""


@handling_group.group("rate")
def handling_rate_group() -> None:
    """The handling tariff: cents per unit for receiving or shipping."""


@handling_rate_group.command("set")
@click.option("--kind", type=click.Choice(KINDS), required=True, help="receipt or shipment.")
@click.option("--rate", "rate_text", required=True, help="Per unit, for example 0.25.")
@click.option("--currency", default=None, help="Three-letter currency. Default: configured one.")
@click.option("--from", "effective_from", required=True, help="Day the rate starts, YYYY-MM-DD.")
@click.pass_obj
def rate_set_command(
    app: AppContext, kind: str, rate_text: str, currency: str | None, effective_from: str
) -> int:
    """Set the handling rate for one kind of document from a day."""
    spec = validate_spec(
        HandlingRateSpec,
        document_kind=kind,
        cents_per_unit=Money.parse(rate_text, field="rate").cents,
        currency=currency or app.config.currency,
        effective_from=day_from_text(effective_from, field="from"),
    )
    rate = app.write(handling.set_rate, spec=spec)
    emit_line(
        f"handling rate for {rate.document_kind.value} is "
        f"{Money(rate.cents_per_unit).format()} {rate.currency} per unit "
        f"from {rate.effective_from.isoformat()}"
    )
    return 0


@handling_rate_group.command("list")
@click.option("--kind", type=click.Choice(KINDS), default=None)
@click.pass_obj
def rate_list_command(app: AppContext, kind: str | None) -> int:
    """List the handling rates, newest first."""
    database = app.require_database()
    today = app.today()

    def state(rate: handling.HandlingRate) -> str:
        if rate.effective_from > today:
            return "not yet in force"
        current = handling.rate_on(database.read(), rate.document_kind, today)
        return "in force" if current and current.id == rate.id else "past"

    found = handling.list_rates(database.read(), kind=None if kind is None else HandlingKind(kind))
    if app.json_output:
        emit_json(
            {
                "rates": [
                    {
                        "document_kind": rate.document_kind.value,
                        "cents_per_unit": rate.cents_per_unit,
                        "currency": rate.currency,
                        "effective_from": rate.effective_from.isoformat(),
                        "in_force": state(rate) == "in force",
                        "effect": state(rate),
                    }
                    for rate in found
                ],
                "count": len(found),
            }
        )
        return 0
    if not found:
        emit_line("no handling rates")
        return 0
    for rate in found:
        emit_line(
            f"{rate.document_kind.value}: {Money(rate.cents_per_unit).format()} "
            f"{rate.currency} per unit from {rate.effective_from.isoformat()} ({state(rate)})"
        )
    return 0


@handling_group.command("run")
@click.option("--from", "period_start", required=True, help="First day billed, YYYY-MM-DD.")
@click.option("--to", "period_end", required=True, help="Day the period ends, YYYY-MM-DD.")
@click.pass_obj
def run_command(app: AppContext, period_start: str, period_end: str) -> int:
    """Price the handling of one period and issue the charges."""
    start = day_from_text(period_start, field="from")
    end = day_from_text(period_end, field="to")
    issued = app.write(handling.run, period_start=start, period_end=end)
    total = handling.total_of(issued)
    if app.json_output:
        emit_json(
            {
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "charges": [
                    {
                        "id": charge.id,
                        "cents_per_unit": charge.cents_per_unit,
                        "rate_parts": _parts(charge),
                        "document_kind": charge.document_kind.value,
                        "reference_id": charge.reference_id,
                        "quantity": f"{charge.quantity_milli / MILLI:.3f}",
                        "amount": charge.amount.format(),
                        "currency": charge.currency,
                    }
                    for charge in issued
                ],
                "count": len(issued),
                "total": total.format(),
                "currency": issued[0].currency if issued else app.config.currency,
            }
        )
        return 0
    if not issued:
        emit_line("nothing to bill for this period")
        return 0
    for charge in issued:
        _show_rates(charge)
    emit_line(f"{len(issued)} handling charges, total {total.format()} {issued[0].currency}")
    return 0


@handling_group.command("show")
@click.option("--from", "period_start", default=None, help="Only this period's first day.")
@click.option("--to", "period_end", default=None, help="Only this period's last day.")
@click.pass_obj
def show_command(app: AppContext, period_start: str | None, period_end: str | None) -> int:
    """List the handling charges already issued."""
    database = app.require_database()
    found = handling.charges(
        database.read(),
        period_start=None if period_start is None else day_from_text(period_start, field="from"),
        period_end=None if period_end is None else day_from_text(period_end, field="to"),
    )
    if app.json_output:
        emit_json(
            {
                "charges": [
                    {
                        "id": charge.id,
                        "cents_per_unit": charge.cents_per_unit,
                        "rate_parts": _parts(charge),
                        "document_kind": charge.document_kind.value,
                        "reference_id": charge.reference_id,
                        "quantity": f"{charge.quantity_milli / MILLI:.3f}",
                        "amount": charge.amount.format(),
                        "period_start": charge.period_start.isoformat(),
                        "period_end": charge.period_end.isoformat(),
                    }
                    for charge in found
                ],
                "count": len(found),
            }
        )
        return 0
    if not found:
        emit_line("no handling charges")
        return 0
    for charge in found:
        _show_rates(charge)
        emit_line(
            f"{charge.period_start.isoformat()}..{charge.period_end.isoformat()} "
            f"{charge.document_kind.value} {charge.reference_id}: "
            f"{charge.amount.format()} {charge.currency}"
        )
    return 0


def _parts(charge: handling.HandlingCharge) -> list[dict[str, int]]:
    return [
        {"quantity_milli": q, "cents_per_unit": p}
        for q, p in charge.rate_parts or ((charge.quantity_milli, charge.cents_per_unit),)
    ]


def _show_rates(charge: handling.HandlingCharge) -> None:
    for part in _parts(charge):
        emit_line(
            f"{charge.id} {part['quantity_milli'] / MILLI:.3f} at "
            f"{Money(part['cents_per_unit']).format()}"
        )
