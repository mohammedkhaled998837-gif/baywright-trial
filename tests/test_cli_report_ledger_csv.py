"""The ledger-wide reports as files: what was billed each month, and what each customer owes."""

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


def test_the_billed_months_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    target = tmp_path / "revenue.csv"
    printed = invoke("report", "revenue", "--csv", str(target))
    assert printed.exit_code == 0
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "MONTH,INVOICES,INVOICED,PAID,CREDITED,WRITTEN OFF,OPEN"
    assert lines[1] == f"{TODAY.year:04d}-{TODAY.month:02d},1,{total},0.00,0.00,0.00,{total}"


def test_the_customer_balances_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    target = tmp_path / "balances.csv"
    printed = invoke("report", "balances", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,INVOICES,INVOICED,PAID,CREDITED,WRITTEN OFF,OPEN"
    assert lines[1] == f"CUS-1,1,{total},0.00,0.00,0.00,{total}"
