"""The late-arrivals page: the warehouse month, the lateness in days, and one supplier at a time."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def a_late_receipt(invoke: Invoke, database: Database) -> None:
    """The seeded delivery, promised the first of March and posted the fourth, three hours ahead."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE receipt SET expected_at = '2026-03-01T09:00:00.000000+00:00',"
            " posted_at = '2026-03-04T02:00:00.000000+00:00'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_a_late_delivery_is_counted_in_warehouse_days(invoke: Invoke, database: Database) -> None:
    """Posted the fourth against a first-of-March promise is three days late, both days local."""
    a_late_receipt(invoke, database)
    report = json.loads(invoke("--json", "report", "receipt-late").stdout)
    assert report["months"][0]["month"] == "2026-03"
    assert report["months"][0]["worst_days"] == 3


def test_a_delivery_posted_in_the_evening_belongs_to_the_next_month(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC on the last of March is already April three hours ahead."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE receipt SET expected_at = '2026-03-30T09:00:00.000000+00:00',"
            " posted_at = '2026-03-31T22:30:00.000000+00:00'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
    report = json.loads(invoke("--json", "report", "receipt-late").stdout)
    assert [row["month"] for row in report["months"]] == ["2026-04"]


def test_the_page_can_be_narrowed_to_one_supplier(invoke: Invoke, database: Database) -> None:
    """A planner asks whose promises to build on, so one supplier gets a page of their own."""
    a_late_receipt(invoke, database)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-2")
    invoke("receipt", "add-line", "DN-2", "--item", "MILK-1", "--quantity", "5")
    invoke("receipt", "post", "DN-2")
    with database.transaction() as tx:
        tx.execute(
            "UPDATE receipt SET expected_at = '2026-05-01T09:00:00.000000+00:00',"
            " posted_at = '2026-05-09T09:00:00.000000+00:00' WHERE number = 'DN-2'"
        )
    everything = json.loads(invoke("--json", "report", "receipt-late").stdout)
    assert len(everything["months"]) == 2
    narrowed = json.loads(invoke("--json", "report", "receipt-late", "--supplier", "SUP-2").stdout)
    assert [row["month"] for row in narrowed["months"]] == ["2026-05"]
    assert narrowed["months"][0]["worst_days"] == 8
