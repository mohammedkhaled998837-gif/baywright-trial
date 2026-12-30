"""The customer scorecard: every report's figure for one customer in the same row."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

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


def test_a_customer_with_no_trade_has_no_row(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "scorecard").stdout)
    assert found["count"] == 0
    printed = invoke("report", "scorecard")
    assert "no customer has traded" in printed.stdout


def test_the_row_carries_the_billing_and_the_open_money(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    found = json.loads(invoke("--json", "report", "scorecard").stdout)
    assert found["count"] == 1
    row = found["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["name"] == "Cafe Nile"
    assert row["billed"] == total
    assert row["received"] == "0.00"
    assert row["orders"] == 1
    assert row["fill"] == 1.0
    assert row["days_to_pay"] is None
    assert row["charged"] == "0.00"
    assert row["open"] == total
    assert row["held"] is False


def test_a_paid_bill_shows_the_days_it_took(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "scorecard").stdout)
    row = found["customers"][0]
    assert row["received"] == total
    assert row["open"] == "0.00"
    assert row["days_to_pay"] is not None


def test_a_held_customer_says_so_on_the_row(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced")
    found = json.loads(invoke("--json", "report", "scorecard").stdout)
    assert found["customers"][0]["held"] is True


def test_one_customer_can_be_read_alone_and_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    mine = json.loads(invoke("--json", "report", "scorecard", "--customer", "CUS-1").stdout)
    assert mine["count"] == 1
    other = json.loads(invoke("--json", "report", "scorecard", "--customer", "CUS-9").stdout)
    assert other["count"] == 0
    target = tmp_path / "scorecard.csv"
    printed = invoke("report", "scorecard", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,NAME,BILLED,RECEIVED,ORDERS,FILL,DAYS TO PAY,CHARGED,OPEN"
    assert lines[1].startswith("CUS-1,Cafe Nile,")
