"""Commands for handling charges: the work of receiving and shipping, priced.

A handling tariff is dated like the storage tariff, and a run prices one period
from the documents the ledger already holds. A retry of the same
window can fill gaps. Each document is billed once.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.context import AppContext
from baywright.cli.options import PERIOD_END, PERIOD_START, RATE_CURRENCY, RATE_FROM
from baywright.cli.render import emit_json, emit_line
from baywright.cli.render.billing_records import emit_run, handling_dict, rate_effects, show_rates
from baywright.money import Money
from baywright.spec.base import validate_spec
from baywright.spec.enums import HandlingKind
from baywright.spec.handling import HandlingRateSpec
from baywright.store import handling

KINDS = [kind.value for kind in HandlingKind]


@click.group("handling")
def handling_group() -> None:
    """Handling charges: the work of receiving and shipping."""


@handling_group.group("rate")
def handling_rate_group() -> None:
    """The handling tariff: cents per unit for receiving or shipping."""


@handling_rate_group.command("set")
@click.option("--kind", type=click.Choice(KINDS), required=True, help="receipt or shipment.")
@click.option("--rate", "rate_text", required=True, help="Per unit, for example 0.25.")
@RATE_CURRENCY
@RATE_FROM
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
    found = handling.list_rates(database.read(), kind=None if kind is None else HandlingKind(kind))
    effects = rate_effects(app, found)
    if app.json_output:
        emit_json(
            {
                "rates": [
                    {
                        "document_kind": rate.document_kind.value,
                        "cents_per_unit": rate.cents_per_unit,
                        "currency": rate.currency,
                        "effective_from": rate.effective_from.isoformat(),
                        "in_force": effects[rate.id] == "in force",
                        "effect": effects[rate.id],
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
            f"{rate.currency} per unit from {rate.effective_from.isoformat()} ({effects[rate.id]})"
        )
    return 0


@handling_group.command("run")
@PERIOD_START
@PERIOD_END
@click.pass_obj
def run_command(app: AppContext, period_start: str, period_end: str) -> int:
    """Price the handling of one period and issue the charges."""
    start = day_from_text(period_start, field="from")
    end = day_from_text(period_end, field="to")
    issued = app.write(handling.run, period_start=start, period_end=end)
    return emit_run(app, "handling", start, end, issued, handling.total_of(issued))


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
                        **handling_dict(charge),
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
        show_rates(charge)
        emit_line(
            f"{charge.period_start.isoformat()}..{charge.period_end.isoformat()} "
            f"{charge.document_kind.value} {charge.reference_id}: "
            f"{charge.amount.format()} {charge.currency}"
        )
    return 0
