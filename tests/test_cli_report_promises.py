"""The promise report: which customers keep their word, in counts and in money."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
LATER = (TODAY + timedelta(days=30)).isoformat()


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


def test_a_broken_promise_is_counted_with_its_money(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    found = json.loads(invoke("--json", "report", "promises", "--as-of", LATER).stdout)
    entry = found["customers"][0]
    assert entry["customer"] == "CUS-1"
    assert entry["broken"] == 1
    assert entry["kept"] == 0
    assert entry["broken_money"] == total


def test_a_kept_promise_is_counted_apart_from_a_broken_one(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "promises", "--as-of", LATER).stdout)
    assert found["customers"][0]["kept"] == 1
    assert found["customers"][0]["broken"] == 0


def test_a_standing_promise_is_counted_while_its_day_is_ahead(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", LATER)
    found = json.loads(invoke("--json", "report", "promises").stdout)
    assert found["customers"][0]["standing"] == 1
    assert found["customers"][0]["broken"] == 0


def test_a_customer_with_no_promises_is_not_on_the_page(invoke: Invoke) -> None:
    an_invoice(invoke)
    printed = invoke("report", "promises")
    assert printed.exit_code == 0
    assert "no customer has promised" in printed.stdout


def test_the_promise_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    target = tmp_path / "promises.csv"
    printed = invoke("report", "promises", "--as-of", LATER, "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,KEPT,BROKEN,STANDING,BROKEN MONEY,PROMISED MONEY"
    assert lines[1].startswith("CUS-1,0,1,0,")


def test_the_promise_page_is_printed_with_its_columns(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    printed = invoke("report", "promises", "--as-of", LATER)
    assert "BROKEN MONEY" in printed.stdout
    assert "CUS-1" in printed.stdout


def test_the_page_can_be_narrowed_to_one_customer(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    mine = json.loads(
        invoke("--json", "report", "promises", "--customer", "CUS-1", "--as-of", LATER).stdout
    )
    assert mine["count"] == 1
    other = json.loads(
        invoke("--json", "report", "promises", "--customer", "CUS-9", "--as-of", LATER).stdout
    )
    assert other["count"] == 0


def test_the_promises_can_be_read_by_the_month_they_were_made_for(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", LATER)
    found = json.loads(invoke("--json", "report", "promises", "--by-month").stdout)
    assert found["count"] == 1
    month = found["months"][0]
    assert month["month"] == LATER[:7]
    assert month["made"] == 1
    assert month["kept"] == 0
    assert month["broken"] == 0
    assert month["standing"] == 1
    printed = invoke("report", "promises", "--by-month")
    assert LATER[:7] in printed.stdout
    assert "0 promises broken" in printed.stdout


def test_a_broken_month_says_what_it_was_worth(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", LATER)
    later = (TODAY + timedelta(days=60)).isoformat()
    found = json.loads(
        invoke("--json", "report", "promises", "--by-month", "--as-of", later).stdout
    )
    month = found["months"][0]
    assert month["broken"] == 1
    assert month["broken_money"] == total
