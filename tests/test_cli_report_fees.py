"""The charges page: what was added to bills after issue, by customer."""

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


def test_an_empty_page_says_nothing_was_charged(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "fees")
    assert printed.exit_code == 0
    assert "nothing has been charged after issue" in printed.stdout


def test_a_charge_is_counted_against_the_customer(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "pallet repair")
    found = json.loads(invoke("--json", "report", "fees").stdout)
    assert found["count"] == 1
    entry = found["customers"][0]
    assert entry["customer"] == "CUS-1"
    assert entry["charges"] == 1
    assert entry["reversals"] == 0
    assert entry["amount"] == "25.00"
    printed = invoke("report", "fees")
    assert "CUS-1" in printed.stdout
    assert "25.00" in printed.stdout


def test_a_charge_taken_back_is_counted_apart_and_netted_off(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "pallet repair")
    invoke("invoice", "uncharge", "INV-1", "--amount", "25.00", "--reason", "charged in error")
    found = json.loads(invoke("--json", "report", "fees").stdout)
    entry = found["customers"][0]
    assert entry["charges"] == 1
    assert entry["reversals"] == 1
    assert entry["amount"] == "0.00"


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "pallet repair")
    target = tmp_path / "fees.csv"
    printed = invoke("report", "fees", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,CHARGES,TAKEN BACK,AMOUNT"
    assert lines[1] == "CUS-1,1,0,25.00"
