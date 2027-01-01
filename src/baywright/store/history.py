"""Scoped, end-of-warehouse-day reads, including nested comparisons.

The ordinary book stays in main. Connection-local views expose the same columns
to joins, aggregates and detail readers. A mutable row is the version immediately
before the first change after closing. Ledger events use their effective dates.
Only read operations enter this scope. Commands that record a quote do their
writes after leaving it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from functools import wraps
from string import Template
from typing import Concatenate, ParamSpec, TypeVar

from baywright.clock import day_start, to_text
from baywright.db.connection import Transaction
from baywright.db.schema.corrections import ACTIVE_PAYMENTS, VERSIONED
from baywright.db.schema.repairs import OWNED_MOVES, OWNED_STOCK
from baywright.db.schema.reversals import LOSS_ENTRIES, REMAINING_LOSSES, REVISED_ACTIONS
from baywright.store import warehouse

P = ParamSpec("P")
R = TypeVar("R")

# Identifiers come exclusively from the schema. The cutoff is bound separately.
_EVENTS = {
    "invoice_payment": "paid_at",
    "invoice_credit": "credited_at",
    "invoice_writeoff": "written_off_at",
    "invoice_action": "occurred_at",
    "application_cancel": "occurred_at",
    "debt_restoration": "occurred_at",
    "invoice_promise": "noted_at",
    "invoice_reminder": "sent_at",
    "invoice_line": "created_at",
    "move_assignment": "assigned_at",
    "stock_move": "occurred_at",
    "pricing_run": "run_at",
    "audit_log": "occurred_at",
    "storage_rate": "created_at",
    "handling_rate": "created_at",
    "storage_rate_tier": "created_at",
    "pack_confirmation": "created_at",
}
_START = {"invoice": "issued_at", "lot": "received_at"}
_VERSION = Template("""
CREATE TEMP VIEW $table AS
WITH versions AS (
    SELECT *, NULL AS until_at, NULL AS revision FROM main.$table
    UNION ALL
    SELECT *, rowid AS revision FROM main.past_$table
)
SELECT * FROM versions v WHERE $start < (SELECT cutoff FROM report_day ORDER BY rowid DESC LIMIT 1)
AND revision IS (
    SELECT h.rowid FROM main.past_$table h WHERE h.id=v.id
    AND h.until_at >= (SELECT cutoff FROM report_day ORDER BY rowid DESC LIMIT 1)
    ORDER BY h.until_at, h.rowid LIMIT 1
)
""")
_EVENT = Template("""
CREATE TEMP VIEW $table AS SELECT * FROM main.$table
WHERE $stamp < (SELECT cutoff FROM report_day ORDER BY rowid DESC LIMIT 1)
""")


def _views(tx: Transaction) -> None:
    tx.execute("CREATE TEMP TABLE report_day(day TEXT, cutoff TEXT)")
    for table in VERSIONED:
        tx.execute(_VERSION.substitute(table=table, start=_START.get(table, "created_at")))
    for table, stamp in _EVENTS.items():
        tx.execute(_EVENT.substitute(table=table, stamp=stamp))
    tx.execute("""CREATE TEMP VIEW invoice_fee AS SELECT * FROM main.invoice_fee
        WHERE charged_on <= (SELECT day FROM report_day ORDER BY rowid DESC LIMIT 1)""")
    for view in (
        OWNED_MOVES,
        OWNED_STOCK,
        ACTIVE_PAYMENTS,
        REVISED_ACTIONS,
        LOSS_ENTRIES,
        REMAINING_LOSSES,
    ):
        tx.execute(view.replace("CREATE VIEW", "CREATE TEMP VIEW"))


@contextmanager
def at_close(tx: Transaction | None, day: date) -> Iterator[None]:
    if tx is None:
        yield
        return
    previous = tx.report_day
    if previous == day:
        yield
        return
    offset = warehouse.offset_hours(tx)
    cutoff = (
        to_text(day_start(day + timedelta(days=1), offset_hours=offset)) if day < date.max else "Z"
    )
    if previous is None:
        _views(tx)
    tx.execute("INSERT INTO report_day VALUES (?,?)", (day.isoformat(), cutoff))
    tx.report_day = day
    try:
        yield
    finally:
        tx.report_day = previous
        tx.execute("DELETE FROM report_day WHERE rowid=(SELECT MAX(rowid) FROM report_day)")
        if previous is None:
            for table in (
                "remaining_writeoff",
                "writeoff_entry",
                "action_entry",
                "active_payment",
                "stock_on_hand",
                "owned_move",
                "invoice_fee",
                *_EVENTS,
                *VERSIONED,
            ):
                tx.execute(f"DROP VIEW temp.{table}")
            tx.execute("DROP TABLE temp.report_day")


def historical(
    read: Callable[Concatenate[Transaction, P], R],
) -> Callable[Concatenate[Transaction, P], R]:
    """Scope a report and all of its component reads to its named day."""

    @wraps(read)
    def run(tx: Transaction, /, *args: P.args, **kwargs: P.kwargs) -> R:
        day = kwargs["as_of"]
        if not isinstance(day, date):
            raise TypeError("as_of must be a date")
        with at_close(tx, day):
            return read(tx, *args, **kwargs)

    return run
