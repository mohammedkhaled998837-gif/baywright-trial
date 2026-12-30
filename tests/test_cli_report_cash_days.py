"""The daily cash page: what arrived each day and the running total."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def an_invoice(invoke: Invoke) -> str:
    """Issue INV-1 for a priced period and hand back its total."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    issued = json.loads(
        invoke(
            "--json",
            "invoice",
            "issue",
            "--number",
            "INV-1",
            "--customer",
            "CUS-1",
            "--from",
            YESTERDAY,
            "--to",
            TOMORROW,
        ).stdout
    )
    return str(issued["total"])


def test_no_payments_means_no_days(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "cash-days")
    assert printed.exit_code == 0
    assert "no money arrived" in printed.stdout


def test_a_payment_is_a_day_with_a_running_total(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "cash-days").stdout)
    assert found["count"] == 1
    day = found["days"][0]
    assert day["payments"] == 1
    assert day["amount"] == total
    assert day["running"] == total
    assert found["total"] == total
    printed = invoke("report", "cash-days")
    assert "1 days" in printed.stdout
    assert total in printed.stdout


def test_two_payments_on_one_day_add_up(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    # Two halves rather than a fixed first payment: the bill's storage part moves with the hour
    # it is priced at, so a fixed amount is a payment that only sometimes fits inside it.
    half = round(float(total) * 100 // 2)
    first = f"{half / 100:.2f}"
    rest = f"{(round(float(total) * 100) - half) / 100:.2f}"
    invoke("invoice", "pay", "INV-1", "--amount", first)
    invoke("invoice", "pay", "INV-1", "--amount", rest)
    found = json.loads(invoke("--json", "report", "cash-days").stdout)
    day = found["days"][0]
    assert day["payments"] == 2
    assert day["amount"] == total


def test_the_window_decides_which_days_are_listed(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    later = (TODAY + timedelta(days=5)).isoformat()
    found = json.loads(invoke("--json", "report", "cash-days", "--since", later).stdout)
    assert found["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    target = tmp_path / "cash-days.csv"
    printed = invoke("report", "cash-days", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of days" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "DAY,PAYMENTS,AMOUNT,RUNNING"
    assert lines[1].endswith(f",{total},{total}")


def test_a_payment_late_in_the_evening_belongs_to_the_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is already the next day in a warehouse three hours ahead."""
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        tx.execute("UPDATE invoice_payment SET paid_at = '2026-03-01T22:30:00.000000+00:00'")
    found = json.loads(invoke("--json", "report", "cash-days").stdout)
    assert found["days"][0]["day"] == "2026-03-02"
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
    plain = json.loads(invoke("--json", "report", "cash-days").stdout)
    assert plain["days"][0]["day"] == "2026-03-01"
