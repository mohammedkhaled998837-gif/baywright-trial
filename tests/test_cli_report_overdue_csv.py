"""The overdue report as a file."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
LATER = (TODAY + timedelta(days=20)).isoformat()


def a_late_invoice(invoke: Invoke) -> str:
    """Issue INV-1 on seven-day terms and hand back its total."""
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "7")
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


def test_the_overdue_bills_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = a_late_invoice(invoke)
    target = tmp_path / "overdue.csv"
    printed = invoke("report", "overdue", "--as-of", LATER, "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of overdue bills" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "INVOICE,CUSTOMER,DUE,DAYS OVERDUE,OPEN,DISPUTED"
    assert lines[1] == f"INV-1,CUS-1,{(TODAY + timedelta(days=7)).isoformat()},13,{total},"


def test_an_old_unpaid_bill_is_a_write_off_candidate(invoke: Invoke, tmp_path: Path) -> None:
    a_late_invoice(invoke)
    found = json.loads(
        invoke("--json", "report", "overdue", "--as-of", LATER, "--candidates", "10").stdout
    )
    assert found["count"] == 1
    assert found["invoices"][0]["number"] == "INV-1"
    target = tmp_path / "candidates.csv"
    printed = invoke(
        "report", "overdue", "--as-of", LATER, "--candidates", "10", "--csv", str(target)
    )
    assert printed.exit_code == 0
    assert "wrote 1 rows of overdue bills" in printed.stdout


def test_a_bill_younger_than_the_age_is_not_a_candidate(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    found = json.loads(
        invoke("--json", "report", "overdue", "--as-of", LATER, "--candidates", "30").stdout
    )
    assert found["count"] == 0
    printed = invoke("report", "overdue", "--as-of", LATER, "--candidates", "30")
    assert "old enough with nothing paid" in printed.stdout


def test_a_bill_with_a_payment_against_it_is_not_a_candidate(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    found = json.loads(
        invoke("--json", "report", "overdue", "--as-of", LATER, "--candidates", "10").stdout
    )
    assert found["count"] == 0


def test_an_age_of_nothing_is_refused(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    refused = invoke("report", "overdue", "--as-of", LATER, "--candidates", "0")
    assert refused.exit_code == 1
    assert "at least a day" in refused.stderr
