"""The slipped-promise page: bills whose payment day moved."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
FIRST = (TODAY + timedelta(days=7)).isoformat()
SECOND = (TODAY + timedelta(days=14)).isoformat()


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


def test_one_promise_is_not_a_slip(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", FIRST)
    printed = invoke("report", "promise-slips")
    assert printed.exit_code == 0
    assert "no bill has had its payment day moved" in printed.stdout


def test_two_dates_on_one_bill_are_a_slip(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", FIRST)
    invoke("invoice", "promise", "INV-1", "--on", SECOND)
    found = json.loads(invoke("--json", "report", "promise-slips").stdout)
    assert found["count"] == 1
    entry = found["bills"][0]
    assert entry["invoice"] == "INV-1"
    assert entry["customer"] == "CUS-1"
    assert entry["moves"] == 2
    assert entry["dates"] == [FIRST, SECOND]
    assert entry["open"] == total
    assert found["moves"] == 2
    printed = invoke("report", "promise-slips")
    assert "INV-1" in printed.stdout
    assert "2 promises between them" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", FIRST)
    invoke("invoice", "promise", "INV-1", "--on", SECOND)
    target = tmp_path / "slips.csv"
    printed = invoke("report", "promise-slips", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of bills" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "INVOICE,CUSTOMER,MOVES,DATES,OPEN"
    assert lines[1].startswith(f"INV-1,CUS-1,2,{FIRST} {SECOND},")
