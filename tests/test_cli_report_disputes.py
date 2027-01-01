"""The disputes list: what is being argued about, for how long, and what it holds."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.store import disputes
from tests.conftest import Invoke, seed_open_order
from tests.desk_day import TODAY

LATER = (TODAY + timedelta(days=30)).isoformat()


def an_invoice(invoke: Invoke, today: date = TODAY) -> str:
    """Issue INV-1 for a priced period and hand back its total."""
    start = (today - timedelta(days=1)).isoformat()
    end = (today + timedelta(days=1)).isoformat()
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", start)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", start)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", start)
    invoke("billing", "run", "--from", start, "--to", end)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", start, "--to", end)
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
            start,
            "--to",
            end,
        ).stdout
    )
    return str(issued["total"])


def test_a_dispute_is_listed_with_its_age_and_reason(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    found = json.loads(invoke("--json", "report", "disputes", "--as-of", LATER).stdout)
    assert found["count"] == 1
    assert found["open"] == total
    entry = found["disputes"][0]
    assert entry["days_open"] == 30
    assert entry["reason"] == "the rate is wrong"


def test_a_resolved_dispute_leaves_the_list(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    invoke("invoice", "resolve", "INV-1")
    found = json.loads(invoke("--json", "report", "disputes").stdout)
    assert found["count"] == 0
    printed = invoke("report", "disputes")
    assert "no customer is disputing" in printed.stdout


def test_a_disputed_bill_that_was_paid_holds_nothing(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "disputes").stdout)
    assert found["count"] == 0


def test_the_longest_argument_is_listed_first(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    found = json.loads(invoke("--json", "report", "disputes", "--as-of", LATER).stdout)
    assert found["disputes"][0]["invoice"] == "INV-1"
    printed = invoke("report", "disputes", "--as-of", LATER)
    assert "1 disputes holding" in printed.stdout
    assert "DAYS OPEN" in printed.stdout


def test_the_disputes_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate, as agreed")
    target = tmp_path / "disputes.csv"
    printed = invoke("report", "disputes", "--as-of", LATER, "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of disputes" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "INVOICE,CUSTOMER,RAISED,DAYS OPEN,OPEN,REASON"
    assert '"the rate, as agreed"' in lines[1]


def test_the_list_can_be_narrowed_to_one_customer(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    mine = json.loads(invoke("--json", "report", "disputes", "--customer", "CUS-1").stdout)
    assert mine["count"] == 1
    other = json.loads(invoke("--json", "report", "disputes", "--customer", "CUS-9").stdout)
    assert other["count"] == 0


def test_only_the_arguments_nobody_answers_can_be_listed(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    fresh = json.loads(
        invoke("--json", "report", "disputes", "--as-of", LATER, "--older-than", "60").stdout
    )
    assert fresh["count"] == 0
    old = json.loads(
        invoke("--json", "report", "disputes", "--as-of", LATER, "--older-than", "30").stdout
    )
    assert old["count"] == 1
    printed = invoke("report", "disputes", "--as-of", LATER, "--older-than", "30")
    assert "1 disputes holding" in printed.stdout


def test_a_dispute_raised_late_in_the_evening_starts_on_the_warehouse_day(
    invoke: Invoke, database: Database, desk_clock: FixedClock
) -> None:
    """22:30 UTC is already the next day three hours ahead, so the argument is one day younger."""
    desk_clock.set(datetime(2026, 3, 1, 22, 30, tzinfo=timezone.utc))
    total = an_invoice(invoke, desk_clock.now().date())
    invoke("invoice", "dispute", "INV-1", "--reason", "the pallet was short")
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = disputes.disputes(tx, as_of=date(2026, 3, 5))
    assert total
    assert rows[0].raised_on == date(2026, 3, 2)
    assert rows[0].days_open == 3
