"""The billing-lag page: how long after a period ends the bill goes out."""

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


def test_a_bill_issued_the_day_the_period_ends_has_no_lag(invoke: Invoke) -> None:
    an_invoice(invoke)
    found = json.loads(invoke("--json", "report", "billing-lead").stdout)
    assert found["count"] == 1
    entry = found["bills"][0]
    assert entry["invoice"] == "INV-1"
    assert entry["customer"] == "CUS-1"
    assert entry["days"] == 0
    printed = invoke("report", "billing-lead")
    assert "INV-1" in printed.stdout
    assert "at 0 days" in printed.stdout


def test_a_voided_bill_is_left_out(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "issued in error")
    found = json.loads(invoke("--json", "report", "billing-lead").stdout)
    assert found["count"] == 0


def test_the_month_view_groups_the_bills(invoke: Invoke) -> None:
    an_invoice(invoke)
    found = json.loads(invoke("--json", "report", "billing-lead", "--by-month").stdout)
    assert found["count"] == 1
    entry = found["months"][0]
    assert entry["bills"] == 1
    assert entry["average_days"] == 0
    assert entry["worst_days"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "lead.csv"
    printed = invoke("report", "billing-lead", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of bills" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "INVOICE,CUSTOMER,PERIOD END,ISSUED,DAYS"
    assert lines[1].startswith("INV-1,CUS-1,")
