"""The aging report: how old the open money is, in bands and by customer.

Split out of :mod:`baywright.cli.commands.report_finance` when that module grew past a
page; the group object is imported from the report module so the command still appears
under ``bay report`` beside the others.
"""

from __future__ import annotations

from datetime import date

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.cli.render.report import emit_report
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import aging, promises

AGING_HEADERS = ("BUCKET", "INVOICES", "OPEN")


@report_group.command("aging")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to age the invoices to, YYYY-MM-DD. Default: today.",
)
@click.option("--customer", default=None, help="Only this partner's invoices.")
@click.option(
    "--buckets",
    "bucket_spec",
    default=None,
    help="Band edges in days, for example 15,30,60. Default: 30,60,90.",
)
@click.option("--by-customer", "by_customer", is_flag=True, help="One line per customer.")
@click.option(
    "--promised",
    "promised",
    is_flag=True,
    help="Add the money customers have given a date for, band by band.",
)
@click.option(
    "--compare-days",
    "compare_days",
    type=int,
    default=None,
    help="Also show each band against the same band this many days ago.",
)
@CSV_OPTION
@click.pass_obj
def aging_command(
    app: AppContext,
    as_of: str | None,
    customer: str | None,
    bucket_spec: str | None,
    by_customer: bool,
    promised: bool,
    compare_days: int | None,
    csv_target: str | None,
) -> int:
    """Report what is still owed, grouped by how long it has been owed."""
    day = app.today() if as_of is None else day_from_text(as_of, field="as-of")
    edges = aging.BUCKETS if bucket_spec is None else aging.bands_from(bucket_spec)
    database = app.require_database()
    if compare_days is not None:
        return _aging_shift(app, database.read(), day, edges, compare_days, csv_target)
    if by_customer:
        standing_by_customer = (
            promises.standing_by_invoice(database.read(), as_of=day) if promised else None
        )
        return _aging_by_customer(
            app, database.read(), day, edges, csv_target, standing_by_customer
        )
    found = aging.open_invoices(database.read(), as_of=day, customer=customer)
    standing = promises.standing_by_invoice(database.read(), as_of=day) if promised else None
    bands = aging.buckets(
        database.read(), as_of=day, customer=customer, bands=edges, promised=standing
    )
    held = Money(sum(band.held_money.cents for band in bands))
    headers = (
        AGING_HEADERS + (("PROMISED",) if promised else ()) + (("HELD",) if held.cents else ())
    )
    rows = [
        [band.label, str(band.count), band.open.format()]
        + ([band.promised.format()] if promised else [])
        + ([band.held_money.format()] if held.cents else [])
        for band in bands
    ]
    if csv_target is not None:
        return emit_csv(headers=headers, rows=rows, target=csv_target, label="aging bands")
    owed = Money(sum(invoice.open.cents for invoice in found))
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "customer": customer,
                "buckets": [
                    {
                        "bucket": band.label,
                        "count": band.count,
                        "open": band.open.format(),
                        "held_money": band.held_money.format(),
                        "promised": band.promised.format(),
                    }
                    for band in bands
                ],
                "invoices": [
                    {
                        "number": invoice.number,
                        "issued_on": invoice.issued_on.isoformat(),
                        "days_open": invoice.days_open,
                        "open": invoice.open.format(),
                        "currency": invoice.currency,
                    }
                    for invoice in found
                ],
                "count": len(found),
                "open": owed.format(),
                "held_money": held.format(),
            }
        )
        return 0
    if not found and not held.cents:
        emit_line("no invoice owes anything")
        return 0
    emit_line(render_table(headers, rows))
    if held.cents:
        emit_line(f"held money {held.format()}")
    emit_line(f"{len(found)} invoices open, {owed.format()} owed as of {day.isoformat()}")
    return 0


SHIFT_HEADERS = ("BAND", "THEN", "NOW", "MOVED")


def _aging_shift(
    app: AppContext,
    tx: Transaction,
    day: date,
    edges: aging.Bands,
    days: int,
    csv_target: str | None,
) -> int:
    """Each band now against the same band that many days ago."""
    found = aging.shift(tx, as_of=day, days=days, bands=edges)
    held = any(entry.held_before.cents or entry.held_after.cents for entry in found)
    rows = [
        [entry.label, entry.before.format(), entry.after.format(), entry.moved.format()]
        + ([entry.held_before.format(), entry.held_after.format()] if held else [])
        for entry in found
    ]

    def closing() -> str:
        moved = sum(entry.moved.cents for entry in found)
        return f"the book moved by {Money(moved).format()} in {days} days"

    return emit_report(
        app,
        headers=SHIFT_HEADERS + (("HELD THEN", "HELD NOW") if held else ()),
        rows=rows,
        target=csv_target,
        label="bands",
        document=lambda: (
            {
                "as_of": day.isoformat(),
                "days": days,
                "bands": [
                    {
                        "band": entry.label,
                        "then": entry.before.format(),
                        "now": entry.after.format(),
                        "moved": entry.moved.format(),
                        "held_then": entry.held_before.format(),
                        "held_now": entry.held_after.format(),
                    }
                    for entry in found
                ],
            }
        ),
        empty=None,
        closing=closing,
    )


def _aging_by_customer(
    app: AppContext,
    tx: Transaction,
    day: date,
    edges: aging.Bands,
    csv_target: str | None,
    promised: dict[str, int] | None = None,
) -> int:
    """Print the aging report one customer at a time, the biggest debt first."""
    found = aging.by_customer(tx, as_of=day, bands=edges, promised=promised)
    labels = [label for label, _low, _high in edges]
    held = any(entry.held_money.cents for entry in found)
    debtors = [entry for entry in found if entry.open.cents]
    held_only = {
        entry.customer: entry.held_money.format() for entry in found if not entry.open.cents
    }
    headers = (
        ("CUSTOMER", *labels, "TOTAL", "DISPUTED")
        + (("PROMISED",) if promised else ())
        + (("HELD",) if held else ())
    )
    rows = [
        [
            entry.customer,
            *(money.format() for money in entry.amounts),
            entry.open.format(),
            entry.disputed.format(),
        ]
        + ([entry.promised.format()] if promised else [])
        + ([entry.held_money.format()] if held else [])
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=headers, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "buckets": labels,
                "customers": [
                    {
                        "customer": entry.customer,
                        "open": entry.open.format(),
                        "held_money": entry.held_money.format(),
                        "disputed": entry.disputed.format(),
                        "currency": entry.currency,
                        "buckets": {
                            label: amount.format()
                            for label, amount in zip(labels, entry.amounts, strict=True)
                        },
                    }
                    for entry in debtors
                ],
                "held_only": held_only,
                "held_money": Money(sum(e.held_money.cents for e in found)).format(),
                "count": len(debtors),
            }
        )
        return 0
    if not found:
        emit_line("no customer owes anything")
        return 0
    if debtors:
        emit_line(render_table(headers, rows[: len(debtors)]))
    for code, value in held_only.items():
        emit_line(f"{code} held money {value}")
    emit_line(f"{len(debtors)} customers owe money as of {day.isoformat()}")
    return 0
