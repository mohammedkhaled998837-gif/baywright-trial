"""The call list: promises falling due, and late bills nobody promised on."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
TERMS = 7
LATER = (TODAY + timedelta(days=TERMS * 2)).isoformat()
SOON = (TODAY + timedelta(days=3)).isoformat()
FAR = (TODAY + timedelta(days=90)).isoformat()


def an_invoice(invoke: Invoke, *, terms: int | None = None) -> str:
    """Issue INV-1 for a priced period, optionally on payment terms."""
    seed_open_order(invoke)
    if terms is not None:
        invoke("partner", "terms", "CUS-1", "--days", str(terms))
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


def test_a_late_bill_with_no_promise_is_a_call(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS)
    found = json.loads(invoke("--json", "report", "calls", "--as-of", LATER).stdout)
    assert found["calls"][0]["kind"] == "late"
    assert found["calls"][0]["days"] == TERMS


def test_a_promise_due_soon_is_a_call_and_keeps_the_bill_off_the_late_list(
    invoke: Invoke,
) -> None:
    an_invoice(invoke, terms=TERMS)
    invoke("invoice", "promise", "INV-1", "--on", SOON)
    found = json.loads(invoke("--json", "report", "calls").stdout)
    assert len(found["calls"]) == 1
    assert found["calls"][0]["kind"] == "promise"
    assert found["calls"][0]["days"] == 3


def test_a_promise_further_out_is_not_a_call_this_week(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", FAR)
    found = json.loads(invoke("--json", "report", "calls").stdout)
    assert found["calls"] == []
    wide = json.loads(invoke("--json", "report", "calls", "--within-days", "120").stdout)
    assert len(wide["calls"]) == 1


def test_a_broken_promise_comes_back_as_a_late_call(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    found = json.loads(invoke("--json", "report", "calls", "--as-of", LATER).stdout)
    assert found["calls"][0]["kind"] == "late"
    assert found["calls"][0]["days"] == TERMS


def test_a_paid_bill_is_not_on_the_list(invoke: Invoke) -> None:
    total = an_invoice(invoke, terms=TERMS)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    printed = invoke("report", "calls", "--as-of", LATER)
    assert printed.exit_code == 0
    assert "nothing to ring about" in printed.stdout


def test_the_list_is_printed_with_its_reasons(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS)
    printed = invoke("report", "calls", "--as-of", LATER)
    assert "1 calls: 1 late with no promise, 0 promised soon" in printed.stdout
    assert "WHY" in printed.stdout
    assert "late" in printed.stdout


def test_a_negative_window_is_refused(invoke: Invoke) -> None:
    an_invoice(invoke)
    refused = invoke("report", "calls", "--within-days", "-1")
    assert refused.exit_code == 1
    assert "cannot be negative" in refused.stderr


def test_the_call_list_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke, terms=TERMS)
    target = tmp_path / "calls.csv"
    printed = invoke("report", "calls", "--as-of", LATER, "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of calls" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "INVOICE,CUSTOMER,WHY,DAY,DAYS,OPEN"
    assert lines[1].startswith("INV-1,CUS-1,late,")


def test_an_empty_call_list_still_writes_its_header(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "calls.csv"
    printed = invoke("report", "calls", "--csv", str(target))
    assert "wrote 0 rows of calls" in printed.stdout
    assert target.read_text(encoding="utf-8").strip() == "INVOICE,CUSTOMER,WHY,DAY,DAYS,OPEN"


def test_the_call_list_can_be_narrowed_to_one_customer(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS)
    mine = json.loads(
        invoke("--json", "report", "calls", "--as-of", LATER, "--customer", "CUS-1").stdout
    )
    assert len(mine["calls"]) == 1
    other = json.loads(
        invoke("--json", "report", "calls", "--as-of", LATER, "--customer", "CUS-9").stdout
    )
    assert other["calls"] == []
