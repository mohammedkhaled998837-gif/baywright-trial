"""Payment promises: the day a customer said the money would arrive, and whether it did."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
NEXT_WEEK = (TODAY + timedelta(days=7)).isoformat()
LATER = (TODAY + timedelta(days=9)).isoformat()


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


def test_a_promise_is_recorded_and_reads_as_pending(invoke: Invoke) -> None:
    an_invoice(invoke)
    recorded = json.loads(
        invoke(
            "--json", "invoice", "promise", "INV-1", "--on", NEXT_WEEK, "--note", "by phone"
        ).stdout
    )
    assert recorded["promised_on"] == NEXT_WEEK
    assert recorded["note"] == "by phone"
    listed = json.loads(invoke("--json", "invoice", "promises").stdout)
    assert listed["promises"][0]["kept"] is False
    assert listed["promises"][0]["broken"] is False
    assert listed["promises"][0]["days_late"] is None


def test_a_promise_the_money_missed_is_broken_with_its_days(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", NEXT_WEEK)
    listed = json.loads(invoke("--json", "invoice", "promises", "--as-of", LATER).stdout)
    entry = listed["promises"][0]
    assert entry["broken"] is True
    assert entry["kept"] is False
    assert entry["days_late"] == 2


def test_a_promise_the_money_kept_is_not_broken(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", NEXT_WEEK)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    listed = json.loads(invoke("--json", "invoice", "promises", "--as-of", LATER).stdout)
    assert listed["promises"][0]["kept"] is True
    assert listed["promises"][0]["broken"] is False
    assert listed["promises"][0]["days_late"] is None


def test_a_bill_that_owes_nothing_cannot_be_promised(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    refused = invoke("invoice", "promise", "INV-1", "--on", NEXT_WEEK)
    assert refused.exit_code == 1
    assert "owes nothing" in refused.stderr


def test_a_promise_before_the_bill_was_issued_is_refused(invoke: Invoke) -> None:
    an_invoice(invoke)
    long_ago = (TODAY - timedelta(days=30)).isoformat()
    refused = invoke("invoice", "promise", "INV-1", "--on", long_ago)
    assert refused.exit_code == 1
    assert "before the bill was issued" in refused.stderr


def test_the_promises_are_printed_with_their_state(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", NEXT_WEEK)
    printed = invoke("invoice", "promises", "--as-of", LATER)
    assert printed.exit_code == 0
    assert "PROMISED" in printed.stdout
    assert "broken" in printed.stdout
    assert "2" in printed.stdout


def test_no_promises_says_so(invoke: Invoke) -> None:
    an_invoice(invoke)
    printed = invoke("invoice", "promises")
    assert printed.exit_code == 0
    assert "no customer has promised" in printed.stdout


def test_the_promises_can_be_narrowed_to_one_customer(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", NEXT_WEEK)
    mine = json.loads(invoke("--json", "invoice", "promises", "--customer", "CUS-1").stdout)
    assert len(mine["promises"]) == 1
    other = json.loads(invoke("--json", "invoice", "promises", "--customer", "CUS-9").stdout)
    assert other["promises"] == []


def test_the_broken_promises_can_be_listed_alone(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", NEXT_WEEK)
    standing = json.loads(invoke("--json", "invoice", "promises", "--broken").stdout)
    assert standing["promises"] == []
    printed = invoke("invoice", "promises", "--broken")
    assert "no promise the money missed" in printed.stdout
    missed = json.loads(
        invoke("--json", "invoice", "promises", "--broken", "--as-of", LATER).stdout
    )
    assert len(missed["promises"]) == 1
    assert missed["promises"][0]["broken"] is True


def test_the_promises_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", NEXT_WEEK)
    target = tmp_path / "promises.csv"
    printed = invoke("invoice", "promises", "--as-of", LATER, "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of promises" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "INVOICE,CUSTOMER,PROMISED,STATE,DAYS LATE"
    assert lines[1].startswith("INV-1,CUS-1,")
    assert ",broken," in lines[1]
