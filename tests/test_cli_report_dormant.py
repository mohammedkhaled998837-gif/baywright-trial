"""The dormant customers page: who stopped buying, and what they were worth."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
LATER = (TODAY + timedelta(days=200)).isoformat()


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


def test_a_customer_who_ordered_today_is_not_dormant(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "dormant").stdout)
    assert found["count"] == 0
    printed = invoke("report", "dormant")
    assert "every customer has ordered or paid" in printed.stdout


def test_a_customer_who_stopped_is_listed_with_the_dates(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    found = json.loads(invoke("--json", "report", "dormant", "--as-of", LATER).stdout)
    assert found["count"] == 1
    entry = found["customers"][0]
    assert entry["customer"] == "CUS-1"
    assert entry["name"] == "Cafe Nile"
    assert entry["last_order"] is not None
    assert entry["last_payment"] is None
    assert entry["quiet_days"] >= 90
    assert entry["billed"] == total
    assert entry["owes"] == total


def test_the_window_decides_who_counts(invoke: Invoke) -> None:
    an_invoice(invoke)
    wide = json.loads(
        invoke("--json", "report", "dormant", "--as-of", LATER, "--quiet-days", "500").stdout
    )
    assert wide["count"] == 0


def test_a_customer_who_paid_late_is_not_dormant(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "dormant").stdout)
    assert found["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "dormant.csv"
    printed = invoke("report", "dormant", "--as-of", LATER, "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of dormant customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,NAME,LAST ORDER,LAST PAID,QUIET DAYS,BILLED,OWES"
    assert lines[1].startswith("CUS-1,Cafe Nile,")
