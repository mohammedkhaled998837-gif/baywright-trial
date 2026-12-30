"""The allowances page: what was written off and credited, by the reason given."""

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


def test_an_empty_book_has_no_allowances(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "allowances")
    assert printed.exit_code == 0
    assert "nothing has been written off or credited" in printed.stdout


def test_a_write_off_is_grouped_by_its_reason(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "customer gone")
    found = json.loads(invoke("--json", "report", "allowances").stdout)
    assert found["count"] == 1
    entry = found["reasons"][0]
    assert entry["reason"] == "customer gone"
    assert entry["written_off"] == 1
    assert entry["credited"] == 0
    assert found["total"] != "0.00"
    printed = invoke("report", "allowances")
    assert "customer gone" in printed.stdout
    assert "given up or back" in printed.stdout


def test_a_credit_is_grouped_by_its_reason_too(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "the rate was wrong")
    found = json.loads(invoke("--json", "report", "allowances").stdout)
    assert found["count"] == 1
    entry = found["reasons"][0]
    assert entry["reason"] == "the rate was wrong"
    assert entry["credited"] == 1
    assert entry["written_off"] == 0
    assert entry["credited_money"] == "1.00"


def test_the_page_can_be_bounded_by_a_day(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "customer gone")
    later = (TODAY + timedelta(days=30)).isoformat()
    found = json.loads(invoke("--json", "report", "allowances", "--since", later).stdout)
    assert found["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "customer gone")
    target = tmp_path / "allowances.csv"
    printed = invoke("report", "allowances", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of reasons" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "REASON,WRITTEN OFF,CREDITED,WRITTEN OFF MONEY,CREDITED MONEY"
    assert lines[1].startswith("customer gone,1,0,")
