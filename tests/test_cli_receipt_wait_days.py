"""The receipt-wait page: the warehouse month and the wait counted on the same calendar."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def a_receipt_across_the_month_end(invoke: Invoke, database: Database) -> None:
    """A delivery opened at 22:30 on the last of March and posted the next morning, ahead of UTC."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE receipt SET created_at = '2026-03-31T22:30:00.000000+00:00',"
            " posted_at = '2026-04-01T05:00:00.000000+00:00'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_a_receipt_opened_in_the_evening_belongs_to_the_next_month(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC on the last of March is already April three hours ahead."""
    a_receipt_across_the_month_end(invoke, database)
    report = json.loads(invoke("--json", "report", "receipt-wait").stdout)
    assert [row["month"] for row in report["months"]] == ["2026-04"]


def test_the_wait_is_counted_between_warehouse_days(invoke: Invoke, database: Database) -> None:
    """Arrived the second and posted the fourth is two days of waiting, not three."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE receipt SET created_at = '2026-03-01T22:30:00.000000+00:00',"
            " posted_at = '2026-03-04T02:00:00.000000+00:00'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
    report = json.loads(invoke("--json", "report", "receipt-wait").stdout)
    assert report["months"][0]["average_days"] == 2
    assert report["months"][0]["longest"] == 2


def test_the_page_can_be_asked_for_the_newest_month_only(
    invoke: Invoke, database: Database
) -> None:
    """A quarter's comparison does not want the year of rows before it."""
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    with database.transaction() as tx:
        tx.execute(
            "UPDATE receipt SET created_at = '2026-03-01T08:00:00.000000+00:00'"
            " WHERE number = 'DN-1'"
        )
        tx.execute(
            "UPDATE receipt SET created_at = '2026-05-10T08:00:00.000000+00:00'"
            " WHERE number = 'DN-2'"
        )
    everything = json.loads(invoke("--json", "report", "receipt-wait").stdout)
    assert [row["month"] for row in everything["months"]] == ["2026-03", "2026-05"]
    newest = json.loads(invoke("--json", "report", "receipt-wait", "--months", "1").stdout)
    assert [row["month"] for row in newest["months"]] == ["2026-05"]
