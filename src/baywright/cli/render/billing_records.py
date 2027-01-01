"""One mapping and one table row per tariff and per charge.

Storage and handling are priced by dated tariffs, and the charges they issue
are what an invoice collects.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from baywright.cli.context import AppContext
from baywright.cli.render.output import emit_json, emit_line
from baywright.money import Money
from baywright.quantity import MILLI_PER_UNIT, Quantity
from baywright.store import billing, handling, tariff
from baywright.store.billing import StorageCharge, StorageRate
from baywright.store.handling import HandlingCharge, HandlingRate
from baywright.store.tiers import RateTier

RATE_HEADERS = ("KIND", "PER UNIT/DAY", "CURRENCY", "FROM", "STATUS")
CHARGE_HEADERS = ("PERIOD", "LOCATION", "ITEM", "LOT", "QTY-DAYS", "RATE", "AMOUNT", "OWNER", "ID")


def rate_dict(rate: StorageRate) -> dict[str, object]:
    """One storage tariff as a JSON-ready mapping."""
    return {
        "id": rate.id,
        "location_kind": rate.location_kind.value,
        "cents_per_unit_day": rate.cents_per_unit_day,
        "currency": rate.currency,
        "effective_from": rate.effective_from.isoformat(),
        "status": rate.status.value,
    }


def tier_dict(tier: RateTier) -> dict[str, object]:
    """One block of a tiered storage tariff as a JSON-ready mapping."""
    return {
        "id": tier.id,
        "rate_id": tier.rate_id,
        "up_to": None if tier.up_to_milli is None else Quantity(tier.up_to_milli).format(),
        "cents_per_unit_day": tier.cents_per_unit_day,
    }


def rate_row(rate: StorageRate) -> list[str]:
    """One storage tariff as a table row, priced per unit per day."""
    return [
        rate.location_kind.value,
        f"{rate.cents_per_unit_day / 100:.2f}",
        rate.currency,
        rate.effective_from.isoformat(),
        rate.status.value,
    ]


def charge_dict(charge: StorageCharge) -> dict[str, object]:
    """One issued storage charge as a JSON-ready mapping."""
    return {
        "id": charge.id,
        "period_start": charge.period_start.isoformat(),
        "period_end": charge.period_end.isoformat(),
        "days": charge.days,
        "segment_start": (charge.segment_start or charge.period_start).isoformat(),
        "segment_end": (charge.segment_end or charge.period_end).isoformat(),
        "location_id": charge.location_id,
        "item_id": charge.item_id,
        "lot_id": charge.lot_id,
        "owner_id": charge.owner_id,
        "owner": charge.owner or "unassigned",
        "quantity_days": Quantity(charge.quantity_days_milli).format(),
        "cents_per_unit_day": charge.cents_per_unit_day,
        "currency": charge.currency,
        "amount": charge.amount.format(),
    }


def charge_row(
    charge: StorageCharge,
    *,
    item_label: str | None = None,
    lot_label: str | None = None,
    location_label: str | None = None,
) -> list[str]:
    """One storage charge as a table row, with the codes an operator reads."""
    return [
        (
            f"{charge.segment_start or charge.period_start} to "
            f"{charge.segment_end or charge.period_end}"
        ),
        location_label or charge.location_id,
        item_label or charge.item_id,
        lot_label or "",
        Quantity(charge.quantity_days_milli).format(),
        f"{charge.cents_per_unit_day / 100:.2f}",
        charge.amount.format(),
        charge.owner or "unassigned",
        charge.id,
    ]


def _units(milli: int) -> str:
    whole, part = divmod(milli, MILLI_PER_UNIT)
    return f"{whole}.{part:03}"


def _parts(charge: HandlingCharge) -> tuple[tuple[int, int], ...]:
    return charge.rate_parts or ((charge.quantity_milli, charge.cents_per_unit),)


def handling_dict(charge: HandlingCharge) -> dict[str, object]:
    return {
        "id": charge.id,
        "cents_per_unit": charge.cents_per_unit,
        "rate_parts": [{"quantity_milli": q, "cents_per_unit": p} for q, p in _parts(charge)],
        "document_kind": charge.document_kind.value,
        "reference_id": charge.reference_id,
        "quantity": _units(charge.quantity_milli),
        "amount": charge.amount.format(),
    }


def show_rates(charge: HandlingCharge) -> None:
    for quantity, rate in _parts(charge):
        emit_line(f"{charge.id} {_units(quantity)} at {Money(rate).format()}")


def emit_run(
    app: AppContext,
    source: str,
    start: date,
    end: date,
    issued: Sequence[StorageCharge | HandlingCharge],
    total: Money,
) -> int:
    """Show the charges and the work left without a rate on either run."""
    missing = tariff.gaps(app.require_database().read(), source, start, end)
    currency = issued[0].currency if issued else app.config.currency
    if app.json_output:
        emit_json(
            {
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "charges": [
                    charge_dict(charge)
                    if isinstance(charge, StorageCharge)
                    else {**handling_dict(charge), "currency": charge.currency}
                    for charge in issued
                ],
                "count": len(issued),
                "missing_rates": missing,
                "total": total.format(),
                "currency": currency,
            }
        )
        return 0
    for gap in missing:
        emit_line(tariff.warning(gap))
    if not issued:
        emit_line("nothing to bill for this period")
        return 0
    for charge in issued:
        if isinstance(charge, HandlingCharge):
            show_rates(charge)
        else:
            emit_line(
                f"{charge.id} {charge.segment_start} to {charge.segment_end} "
                f"at {Money(charge.cents_per_unit_day).format()} = {charge.amount.format()}"
            )
    label = "handling charges" if source == "handling" else "charges"
    emit_line(f"{len(issued)} {label}, total {total.format()} {currency}")
    return 0


def rate_effects(app: AppContext, rates: Sequence[StorageRate | HandlingRate]) -> dict[str, str]:
    """Use the same effective-day lookup for the rate list as for pricing."""
    today = app.today()
    tx = app.require_database().read()
    effects = {}
    for rate in rates:
        if rate.effective_from > today:
            effects[rate.id] = "not yet in force"
            continue
        current = (
            billing.rate_on(tx, rate.location_kind, today)
            if isinstance(rate, StorageRate)
            else handling.rate_on(tx, rate.document_kind, today)
        )
        effects[rate.id] = "in force" if current and current.id == rate.id else "past"
    return effects
