"""Month buckets and promise judgements use the warehouse calendar."""

from __future__ import annotations

from datetime import date

from baywright.db.connection import Database
from baywright.store import move_month, promises
from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def test_a_move_late_on_the_last_evening_is_the_next_warehouse_month(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC on the 31st is already the next month three hours ahead."""
    seed = invoke("init")
    assert seed.exit_code == 0
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk", "--shelf-life-days", "10")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile", "--role", "supplier")
    invoke(
        "location",
        "add",
        "--code",
        "A-01-01",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "100",
    )
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-1",
        "--item",
        "MILK-1",
        "--quantity",
        "10",
        "--lot",
        "L-1",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "post", "DN-1")
    with database.transaction() as tx:
        tx.execute("UPDATE stock_move SET occurred_at = '2026-03-31T22:30:00.000000+00:00'")
        rows = move_month.by_kind(tx)
    assert rows[0][0].month == "2026-04"


def test_a_payment_late_in_the_evening_keeps_a_promise(invoke: Invoke, database: Database) -> None:
    """A payment at 22:30 UTC counts on the next warehouse day, which is the day promised."""
    total = an_invoice(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET issued_at = '2026-02-25T09:00:00.000000+00:00'")
    recorded = invoke("invoice", "promise", "INV-1", "--on", "2026-03-02")
    assert recorded.exit_code == 0, recorded.stderr
    invoke("invoice", "pay", "INV-1", "--amount", total)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice_promise SET noted_at = '2026-03-01T09:00:00.000000+00:00'")
        tx.execute("UPDATE invoice_payment SET paid_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = promises.promises(tx, as_of=date(2026, 3, 5))
    assert rows[0].kept
