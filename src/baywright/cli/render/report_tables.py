"""Columns shared by catalog checks and document waits."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, datetime
from typing import TypeVar

from baywright.cli.context import AppContext
from baywright.cli.render.report import emit_report
from baywright.money import Money
from baywright.store.catalog_checks import ItemName, PartnerName
from baywright.store.lag import Lag, Wait

Row = TypeVar("Row", bound=Wait)


def item_names(
    app: AppContext, items: Sequence[ItemName], target: str | None, *, empty: str, closing: str
) -> int:
    return emit_report(
        app,
        headers=("SKU", "NAME"),
        rows=[[row.sku, row.name] for row in items],
        target=target,
        label="items",
        document=lambda: {
            "count": len(items),
            "items": [{"sku": row.sku, "name": row.name} for row in items],
        },
        empty=empty,
        closing=closing,
    )


def partner_names(
    app: AppContext,
    partners: Sequence[PartnerName],
    target: str | None,
    *,
    label: str,
    empty: str,
    closing: str,
) -> int:
    return emit_report(
        app,
        headers=("CODE", "NAME"),
        rows=[[row.code, row.name] for row in partners],
        target=target,
        label=label,
        document=lambda: {
            "count": len(partners),
            label: [{"code": row.code, "name": row.name} for row in partners],
        },
        empty=empty,
        closing=closing,
    )


def wait_table(
    app: AppContext,
    found: Lag[Row],
    target: str | None,
    *,
    headers: Sequence[str],
    label: str,
    fields: tuple[str, str],
    timestamps: Callable[[Row], tuple[datetime, datetime | None]],
    empty: str,
    closing: Callable[[], str],
) -> int:
    """Print days on the page and keep the full timestamps in JSON."""
    entries = [(row.number, *timestamps(row), row.minutes) for row in found.rows]
    start_key, end_key = fields
    return emit_report(
        app,
        headers=headers,
        rows=[
            [
                number,
                start.date().isoformat(),
                "" if end is None else end.date().isoformat(),
                "" if minutes is None else str(minutes),
            ]
            for number, start, end, minutes in entries
        ],
        target=target,
        label=label,
        document=lambda: {
            "waiting": found.waiting,
            "longest": found.longest,
            "average": found.average,
            label: [
                {
                    "number": number,
                    start_key: start.isoformat(),
                    end_key: None if end is None else end.isoformat(),
                    "minutes": minutes,
                }
                for number, start, end, minutes in entries
            ],
        },
        empty=empty,
        closing=closing,
    )


def bill_delays(
    app: AppContext,
    events: Sequence[tuple[str, str, date, date, int, Money]],
    target: str | None,
    *,
    headers: Sequence[str],
    label: str,
    fields: tuple[str, str],
    empty: str,
    closing: Callable[[], str],
) -> int:
    """One row per event, with days counted from the issue date."""
    events_key, date_key = fields
    return emit_report(
        app,
        headers=headers,
        rows=[
            [invoice, customer, issued.isoformat(), end.isoformat(), str(days), amount.format()]
            for invoice, customer, issued, end, days, amount in events
        ],
        target=target,
        label=label,
        document=lambda: {
            "count": len(events),
            events_key: [
                {
                    "invoice": invoice,
                    "customer": customer,
                    "issued": issued.isoformat(),
                    date_key: end.isoformat(),
                    "days": days,
                    "amount": amount.format(),
                }
                for invoice, customer, issued, end, days, amount in events
            ],
        },
        empty=empty,
        closing=closing,
    )


def customer_delays(
    app: AppContext,
    customers: Sequence[tuple[str, int, int, int, Money]],
    target: str | None,
    *,
    headers: Sequence[str],
    fields: tuple[str, str],
    empty: str,
    closing: Callable[[], str],
) -> int:
    """One row per customer, with average and worst delays in whole days."""
    count_key, amount_key = fields
    return emit_report(
        app,
        headers=headers,
        rows=[
            [customer, str(count), str(days), str(worst), amount.format()]
            for customer, count, days, worst, amount in customers
        ],
        target=target,
        label="customers",
        document=lambda: {
            "count": len(customers),
            "customers": [
                {
                    "customer": customer,
                    count_key: count,
                    "average_days": days,
                    "worst_days": worst,
                    amount_key: amount.format(),
                }
                for customer, count, days, worst, amount in customers
            ],
        },
        empty=empty,
        closing=closing,
    )
