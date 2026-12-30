"""Commands for storage billing: the tariff, and the bill it produces.

A rate is dated, so the command that sets one names the day it starts and refuses
to overwrite an earlier price for the same kind of location. A run prices one
period from the ledger and issues the charges; running the same period twice is
refused, because a bill that can be reissued silently is a bill nobody can
reconcile.
"""

from __future__ import annotations

from datetime import date

import click

from baywright.cli.context import AppContext
from baywright.cli.options import LIMIT_OPTION
from baywright.cli.render import emit_json, emit_line, emit_outcome, emit_records
from baywright.cli.render.billing_records import (
    CHARGE_HEADERS,
    RATE_HEADERS,
    charge_dict,
    charge_row,
    rate_dict,
    rate_row,
    tier_dict,
)
from baywright.cli.render.labels import label_maps
from baywright.errors import InputError
from baywright.money import Money
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.billing import StorageRateSpec
from baywright.spec.enums import LocationKind
from baywright.store import billing
from baywright.store import items as item_store


def day_from_text(text: str, *, field: str) -> date:
    """Turn a YYYY-MM-DD flag into a calendar date, refusing anything else."""
    try:
        return date.fromisoformat(text.strip())
    except ValueError as exc:
        raise InputError("date is not in YYYY-MM-DD form", field=field, value=text) from exc


@click.group("billing")
def billing_group() -> None:
    """Storage billing: what holding stock costs."""


@billing_group.group("rate")
def rate_group() -> None:
    """The storage tariff: cents per unit per day, by location kind."""


@rate_group.command("set")
@click.option(
    "--kind",
    type=click.Choice([kind.value for kind in LocationKind]),
    required=True,
    help="Kind of location the rate applies to.",
)
@click.option("--rate", "rate_text", required=True, help="Per unit per day, for example 0.05.")
@click.option("--currency", default=None, help="Three-letter currency. Default: configured one.")
@click.option("--from", "effective_from", required=True, help="Day the rate starts, YYYY-MM-DD.")
@click.pass_obj
def rate_set_command(
    app: AppContext, kind: str, rate_text: str, currency: str | None, effective_from: str
) -> int:
    """Set the storage rate for one kind of location from a day."""
    spec = validate_spec(
        StorageRateSpec,
        location_kind=kind,
        cents_per_unit_day=Money.parse(rate_text, field="rate").cents,
        currency=currency or app.config.currency,
        effective_from=day_from_text(effective_from, field="from"),
    )
    rate = app.write(billing.set_rate, spec=spec)
    emit_outcome(
        app,
        rate,
        message=(
            f"storage rate for {rate.location_kind.value} is "
            f"{Money(rate.cents_per_unit_day).format()} {rate.currency} per unit per day "
            f"from {rate.effective_from.isoformat()}"
        ),
        as_dict=rate_dict,
    )
    return 0


@rate_group.command("list")
@click.option("--kind", type=click.Choice([kind.value for kind in LocationKind]), default=None)
@click.pass_obj
def rate_list_command(app: AppContext, kind: str | None) -> int:
    """List the storage rates, newest first."""
    found = app.read(billing.list_rates, kind=None if kind is None else LocationKind(kind))
    emit_records(
        app,
        found,
        key="rates",
        headers=RATE_HEADERS,
        row=rate_row,
        as_dict=rate_dict,
        empty="no storage rates",
    )
    return 0


@rate_group.command("tier")
@click.option(
    "--kind",
    type=click.Choice([kind.value for kind in LocationKind]),
    required=True,
    help="Kind of location the tariff is for.",
)
@click.option("--from", "effective_from", required=True, help="Day the tariff starts, YYYY-MM-DD.")
@click.option(
    "--up-to",
    "up_to",
    default=None,
    help="Units of usage this block covers. Omit for the last, open block.",
)
@click.option("--rate", "rate_text", required=True, help="Per unit per day in this block.")
@click.pass_obj
def rate_tier_command(
    app: AppContext, kind: str, effective_from: str, up_to: str | None, rate_text: str
) -> int:
    """Price one block of usage differently from the blocks that come after it."""
    tier = app.write(
        billing.set_tier,
        kind=LocationKind(kind),
        effective_from=day_from_text(effective_from, field="from"),
        up_to=None if up_to is None else Quantity.parse(up_to, field="up-to"),
        cents_per_unit_day=Money.parse(rate_text, field="rate").cents,
    )
    block = (
        "everything above the earlier blocks"
        if tier.up_to_milli is None
        else f"the first {Quantity(tier.up_to_milli).format()} unit-days"
    )
    emit_outcome(
        app,
        tier,
        message=(
            f"storage tier for {kind}: {block} at "
            f"{Money(tier.cents_per_unit_day).format()} {app.config.currency} per unit per day"
        ),
        as_dict=tier_dict,
    )
    return 0


@billing_group.command("run")
@click.option("--from", "period_start", required=True, help="First day billed, YYYY-MM-DD.")
@click.option("--to", "period_end", required=True, help="Day the period ends, YYYY-MM-DD.")
@click.pass_obj
def run_command(app: AppContext, period_start: str, period_end: str) -> int:
    """Price the storage held over a period and issue the charges."""
    start = day_from_text(period_start, field="from")
    end = day_from_text(period_end, field="to")
    issued = app.write(billing.run, period_start=start, period_end=end)
    total = billing.total_of(issued)
    if app.json_output:
        emit_json(
            {
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "charges": [charge_dict(charge) for charge in issued],
                "count": len(issued),
                "total": total.format(),
                "currency": issued[0].currency if issued else app.config.currency,
            }
        )
        return 0
    if not issued:
        emit_line("nothing to bill for this period")
        return 0
    emit_line(f"{len(issued)} charges, total {total.format()} {issued[0].currency}")
    return 0


@billing_group.command("show")
@click.option("--from", "period_start", default=None, help="Only this period's first day.")
@click.option("--to", "period_end", default=None, help="Only this period's last day.")
@LIMIT_OPTION
@click.pass_obj
def show_command(
    app: AppContext, period_start: str | None, period_end: str | None, limit: int
) -> int:
    """List the charges already issued."""
    database = app.require_database()
    found = billing.charges(
        database.read(),
        period_start=None if period_start is None else day_from_text(period_start, field="from"),
        period_end=None if period_end is None else day_from_text(period_end, field="to"),
        limit=limit,
    )
    skus = item_store.skus_by_id(database.read())
    codes, lots = label_maps(database.read())
    emit_records(
        app,
        found,
        key="charges",
        headers=CHARGE_HEADERS,
        row=lambda charge: charge_row(
            charge,
            item_label=skus.get(charge.item_id),
            lot_label=lots.get(charge.lot_id or ""),
            location_label=codes.get(charge.location_id),
        ),
        as_dict=charge_dict,
        empty="no storage charges",
    )
    return 0
