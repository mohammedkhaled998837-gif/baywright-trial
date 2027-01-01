"""The unpriced-receipts page: the warehouse day a delivery landed, and who sent it."""

from __future__ import annotations

import json

import pytest

from baywright.db.connection import Database
from tests.conftest import Invoke
from tests.test_cli_report_unpriced_receipts import a_receipt

pytestmark = pytest.mark.usefixtures("march_book")


def test_a_delivery_posted_in_the_evening_is_dated_the_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is already the second of March three hours ahead, so that is the day it counts."""
    a_receipt(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE receipt SET posted_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
    report = json.loads(
        invoke("--json", "report", "unpriced-receipts", "--as-of", "2026-03-03").stdout
    )
    row = report["receipts"][0]
    assert row["posted"] == "2026-03-02"
    assert row["days"] == 1


def test_the_page_names_the_supplier_by_its_code(invoke: Invoke) -> None:
    """An operator phones the supplier by code; the stored identifier is not a name to read."""
    a_receipt(invoke)
    report = json.loads(invoke("--json", "report", "unpriced-receipts").stdout)
    assert report["receipts"][0]["supplier"] == "SUP-1"
    printed = invoke("report", "unpriced-receipts")
    assert "SUP-1" in printed.stdout
    assert "prt_" not in printed.stdout
