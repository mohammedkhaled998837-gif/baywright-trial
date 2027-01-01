"""The putaway worklist reads its days on the warehouse calendar, and can be asked for one item."""

from __future__ import annotations

import json

import pytest

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

pytestmark = pytest.mark.usefixtures("march_book")


def partly_placed(invoke: Invoke, database: Database) -> None:
    """Leave four of the ten units on the floor, posted at 22:30 UTC on the first of March."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE stock_move SET quantity_milli = 6000"
            " WHERE reference_type = 'putaway' AND quantity_milli > 0"
        )
        tx.execute("UPDATE receipt SET posted_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_a_line_posted_in_the_evening_is_dated_the_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is already the second of March three hours ahead, so that is the day it arrived."""
    partly_placed(invoke, database)
    payload = json.loads(
        invoke("--json", "report", "putaway-worklist", "--as-of", "2026-03-03").stdout
    )
    line = payload["work"][0]
    assert line["posted_on"] == "2026-03-02"
    assert line["age_days"] == 1


def test_the_same_line_reads_a_day_older_against_utc(invoke: Invoke, database: Database) -> None:
    """Without the offset the same delivery would be a day older than the warehouse counted."""
    partly_placed(invoke, database)
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
    payload = json.loads(
        invoke("--json", "report", "putaway-worklist", "--as-of", "2026-03-03").stdout
    )
    line = payload["work"][0]
    assert line["posted_on"] == "2026-03-01"
    assert line["age_days"] == 2


def test_the_worklist_can_be_narrowed_to_one_item(invoke: Invoke, database: Database) -> None:
    """An operator holding the pallet asks about their item and gets only its lines."""
    partly_placed(invoke, database)
    asked = invoke(
        "--json", "report", "putaway-worklist", "--as-of", "2026-03-03", "--sku", "MILK-1"
    )
    found = json.loads(asked.stdout)
    assert [line["sku"] for line in found["work"]] == ["MILK-1"]
    assert found["outstanding"] == "4"


def test_an_item_with_nothing_waiting_reads_as_an_empty_floor(
    invoke: Invoke, database: Database
) -> None:
    """A SKU that is not on the floor leaves the list empty rather than the whole backlog."""
    partly_placed(invoke, database)
    asked = invoke(
        "--json", "report", "putaway-worklist", "--as-of", "2026-03-03", "--sku", "NONE-1"
    )
    payload = json.loads(asked.stdout)
    assert payload["lines"] == 0
    assert payload["oldest"] is None
    printed = invoke("report", "putaway-worklist", "--as-of", "2026-03-03", "--sku", "NONE-1")
    assert "every posted line has reached a shelf" in printed.stdout
