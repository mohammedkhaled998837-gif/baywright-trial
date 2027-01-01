"""The receivables page: the money owed, what is late, what was asked for and what was promised.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others. Every figure
comes from the store module that owns it, so this page cannot disagree with the reports it
summarises.
"""

from __future__ import annotations

from datetime import date

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render import emit_csv, emit_json, emit_line
from baywright.cli.render.report import emit_report
from baywright.money import Money, sum_money
from baywright.store import ar

CUSTOMER_HEADERS = ("CUSTOMER", "NAME", "OPEN", "OVERDUE", "PROMISED", "BROKEN", "EXPECTED")


@report_group.command("ar")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the book by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--within-days",
    "within_days",
    type=int,
    default=14,
    show_default=True,
    help="How long a bill may go without a reminder before it counts as unchased.",
)
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of the whole book.",
)
@click.option("--customer", default=None, help="One customer's line of the book.")
@click.option(
    "--weeks",
    "weeks",
    type=int,
    default=4,
    show_default=True,
    help="How many weeks ahead the expected money covers.",
)
@click.option(
    "--invoices",
    "invoices",
    is_flag=True,
    help="One row per open bill instead of the measures: the export a bookkeeper asks for.",
)
@CSV_OPTION
@click.pass_obj
def ar_command(
    app: AppContext,
    as_of: str | None,
    within_days: int,
    by_customer: bool,
    customer: str | None,
    weeks: int,
    invoices: bool,
    csv_target: str | None,
) -> int:
    """The open book at a glance: owed, late, unchased, promised and charged."""
    day = app.today() if as_of is None else day_from_text(as_of, field="as-of")
    if invoices:
        return _open_bills(app, day, csv_target)
    if customer is not None:
        return _one_customer(app, day, customer)
    if by_customer:
        return _by_customer(app, day, weeks, csv_target)
    if csv_target is not None:
        return _page_csv(app, day, within_days, weeks, csv_target)
    found = app.read(ar.report, as_of=day, within_days=within_days, weeks=weeks)
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "open_invoices": found.open_invoices,
                "open_money": found.open_money.format(),
                "held_money": found.held_money.format(),
                "overdue_invoices": found.overdue_invoices,
                "overdue_money": found.overdue_money.format(),
                "disputed_invoices": found.disputed_invoices,
                "disputed_money": found.disputed_money.format(),
                "unchased_invoices": found.unchased_invoices,
                "unchased_money": found.unchased_money.format(),
                "promised_invoices": found.promised_invoices,
                "promised_money": found.promised_money.format(),
                "broken_promises": found.broken_promises,
                "broken_money": found.broken_money.format(),
                "kept_promises": found.kept_promises,
                "write_off_candidates": found.write_off_candidates,
                "write_off_money": found.write_off_money.format(),
                "expected_weeks": found.expected_weeks,
                "expected_money": found.expected_money.format(),
                "fees": [{"month": month, "amount": money.format()} for month, money in found.fees],
            }
        )
        return 0
    emit_line(f"as of {found.as_of.isoformat()}")
    if found.held_money.cents:
        emit_line(f"held money {found.held_money.format()}")
    emit_line(f"open      {found.open_invoices} bills, {found.open_money.format()}")
    emit_line(f"late      {found.overdue_invoices} bills, {found.overdue_money.format()}")
    emit_line(f"unchased  {found.unchased_invoices} bills, {found.unchased_money.format()}")
    emit_line(f"disputed  {found.disputed_invoices} bills, {found.disputed_money.format()}")
    emit_line(f"promised  {found.promised_invoices} bills, {found.promised_money.format()}")
    emit_line(f"broken    {found.broken_promises} promises, {found.broken_money.format()}")
    emit_line(f"kept      {found.kept_promises} promises")
    emit_line(
        f"expected  {found.expected_money.format()} due in the next {found.expected_weeks} weeks"
    )
    if found.write_off_candidates:
        emit_line(
            f"decide    {found.write_off_candidates} bills with nothing paid, "
            f"{found.write_off_money.format()}"
        )
    if found.fees:
        charged = ", ".join(f"{month} {money.format()}" for month, money in found.fees)
        emit_line(f"charged   {charged}")
    return 0


BILL_HEADERS = (
    "INVOICE",
    "CUSTOMER",
    "NAME",
    "CURRENCY",
    "ISSUED",
    "DUE",
    "TOTAL",
    "PAID",
    "OUTSTANDING",
    "DAYS LATE",
    "DISPUTED",
    "PROMISED",
)


def _bill_row(row: ar.OpenBill) -> list[str]:
    """One open bill as a row of the export."""
    return [
        row.number,
        row.customer,
        row.name,
        row.currency,
        row.issued_on.isoformat(),
        "" if row.due_on is None else row.due_on.isoformat(),
        row.total.format(),
        row.paid.format(),
        row.outstanding.format(),
        str(row.days_late),
        "yes" if row.disputed else "no",
        "" if row.promised_on is None else row.promised_on.isoformat(),
    ]


def _open_bills(app: AppContext, day: date, csv_target: str | None) -> int:
    """One row per open bill: what it is, what is left, and how late it is."""
    rows = app.read(ar.open_bills, as_of=day)

    def closing() -> str:
        outstanding = sum_money([row.outstanding for row in rows])
        return f"{len(rows)} open bills, {outstanding.format()} outstanding"

    return emit_report(
        app,
        headers=BILL_HEADERS,
        rows=[_bill_row(row) for row in rows],
        target=csv_target,
        label="open bills",
        document=lambda: (
            {
                "as_of": day.isoformat(),
                "count": len(rows),
                "outstanding": sum_money([row.outstanding for row in rows]).format(),
                "bills": [
                    {
                        "invoice": row.number,
                        "customer": row.customer,
                        "name": row.name,
                        "currency": row.currency,
                        "issued": row.issued_on.isoformat(),
                        "due": None if row.due_on is None else row.due_on.isoformat(),
                        "total": row.total.format(),
                        "paid": row.paid.format(),
                        "outstanding": row.outstanding.format(),
                        "days_late": row.days_late,
                        "disputed": row.disputed,
                        "promised_on": (
                            None if row.promised_on is None else row.promised_on.isoformat()
                        ),
                    }
                    for row in rows
                ],
            }
        ),
        empty=f"no bill is holding money as of {day.isoformat()}",
        closing=closing,
    )


def _by_customer(app: AppContext, day: date, weeks: int, csv_target: str | None) -> int:
    """The same page, one line per customer."""
    books = app.read(ar.by_customer, as_of=day, weeks=weeks)
    if not app.json_output and csv_target is None:
        for book in books:
            if not book.open_money.cents:
                emit_line(f"{book.customer} held money {book.held_money.format()}")
        books = [b for b in books if b.open_money.cents]
    held = any(b.held_money.cents for b in books)
    rows = [
        [
            book.customer,
            book.name,
            book.open_money.format(),
            book.overdue_money.format(),
            book.promised_money.format(),
            book.broken_money.format(),
            book.expected_money.format(),
        ]
        + ([book.held_money.format()] if held else [])
        for book in books
    ]
    return emit_report(
        app,
        headers=CUSTOMER_HEADERS + (("HELD",) if held else ()),
        rows=rows,
        target=csv_target,
        label="customers",
        document=lambda: (
            {
                "as_of": day.isoformat(),
                "customers": [
                    {
                        "customer": book.customer,
                        "name": book.name,
                        "open": book.open_money.format(),
                        "held_money": book.held_money.format(),
                        "overdue": book.overdue_money.format(),
                        "promised": book.promised_money.format(),
                        "broken": book.broken_money.format(),
                        "expected": book.expected_money.format(),
                    }
                    for book in books
                    if book.open_money.cents
                ],
                "held_only": {
                    book.customer: book.held_money.format()
                    for book in books
                    if not book.open_money.cents
                },
                "held_money": Money(sum(book.held_money.cents for book in books)).format(),
            }
        ),
        empty=f"no customer holds open money as of {day.isoformat()}",
    )


PAGE_HEADERS = ("MEASURE", "BILLS", "AMOUNT")


def _page_csv(app: AppContext, day: date, within_days: int, weeks: int, target: str) -> int:
    """The whole-book page as CSV: one row per measure, with the count behind it."""
    found = app.read(ar.report, as_of=day, within_days=within_days, weeks=weeks)
    rows = [
        ["open", str(found.open_invoices), found.open_money.format()],
        ["late", str(found.overdue_invoices), found.overdue_money.format()],
        ["unchased", str(found.unchased_invoices), found.unchased_money.format()],
        ["disputed", str(found.disputed_invoices), found.disputed_money.format()],
        ["promised", str(found.promised_invoices), found.promised_money.format()],
        ["broken", str(found.broken_promises), found.broken_money.format()],
        ["kept", str(found.kept_promises), ""],
        ["expected", str(found.expected_weeks) + " weeks", found.expected_money.format()],
        ["decide", str(found.write_off_candidates), found.write_off_money.format()],
    ]
    if found.held_money.cents:
        rows.append(["held money", "", found.held_money.format()])
    rows += [["charged " + month, "", money.format()] for month, money in found.fees]
    return emit_csv(headers=PAGE_HEADERS, rows=rows, target=target, label="the book")


def _one_customer(app: AppContext, day: date, customer: str) -> int:
    """One customer's line of the book, or a plain statement that they owe nothing."""
    book = app.read(ar.one_customer, as_of=day, customer=customer)
    if book is None:
        emit_line(f"{customer} holds no open money as of {day.isoformat()}")
        return 0
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "customer": book.customer,
                "name": book.name,
                "open": book.open_money.format(),
                "held_money": book.held_money.format(),
                "overdue": book.overdue_money.format(),
                "promised": book.promised_money.format(),
                "broken": book.broken_money.format(),
            }
        )
        return 0
    emit_line(f"{book.customer} {book.name}")
    if book.held_money.cents:
        emit_line(f"held money {book.held_money.format()}")
    emit_line(f"open      {book.open_money.format()}")
    emit_line(f"late      {book.overdue_money.format()}")
    emit_line(f"promised  {book.promised_money.format()}")
    emit_line(f"broken    {book.broken_money.format()}")
    return 0
