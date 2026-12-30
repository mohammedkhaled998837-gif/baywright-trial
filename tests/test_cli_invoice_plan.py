"""Instalment plans: one balance split into dated parts that add up to it exactly."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
FIRST = (TODAY + timedelta(days=7)).isoformat()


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


def test_a_plan_splits_the_balance_without_losing_a_cent(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    run = json.loads(
        invoke("--json", "invoice", "plan", "INV-1", "--parts", "3", "--first-on", FIRST).stdout
    )
    parts = run["instalments"]
    assert len(parts) == 3
    assert sum(Decimal(part["amount"]) for part in parts) == Decimal(total)
    assert parts[0]["on"] == FIRST
    assert parts[1]["on"] == (TODAY + timedelta(days=37)).isoformat()
    assert run["recorded"] is False


def test_a_plan_can_be_recorded_as_promises(invoke: Invoke) -> None:
    an_invoice(invoke)
    run = json.loads(
        invoke(
            "--json", "invoice", "plan", "INV-1", "--parts", "2", "--first-on", FIRST, "--record"
        ).stdout
    )
    assert run["recorded"] is True
    listed = json.loads(invoke("--json", "invoice", "promises", "INV-1").stdout)
    assert len(listed["promises"]) == 2
    notes = {entry["note"] for entry in listed["promises"]}
    assert notes == {"instalment 1 of 2", "instalment 2 of 2"}


def test_one_part_is_not_a_plan(invoke: Invoke) -> None:
    an_invoice(invoke)
    refused = invoke("invoice", "plan", "INV-1", "--parts", "1", "--first-on", FIRST)
    assert refused.exit_code == 1
    assert "at least two parts" in refused.stderr


def test_too_many_parts_are_refused(invoke: Invoke) -> None:
    an_invoice(invoke)
    refused = invoke("invoice", "plan", "INV-1", "--parts", "13", "--first-on", FIRST)
    assert refused.exit_code == 1
    assert "different conversation" in refused.stderr


def test_a_plan_before_the_period_it_bills_is_refused(invoke: Invoke) -> None:
    an_invoice(invoke)
    long_ago = (TODAY - timedelta(days=30)).isoformat()
    refused = invoke("invoice", "plan", "INV-1", "--parts", "2", "--first-on", long_ago)
    assert refused.exit_code == 1
    assert "before the period" in refused.stderr


def test_a_paid_bill_cannot_be_split(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    refused = invoke("invoice", "plan", "INV-1", "--parts", "2", "--first-on", FIRST)
    assert refused.exit_code == 1
    assert "owes nothing" in refused.stderr


def test_a_disputed_bill_cannot_be_split(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    refused = invoke("invoice", "plan", "INV-1", "--parts", "2", "--first-on", FIRST)
    assert refused.exit_code == 1
    assert "disputed" in refused.stderr


def test_the_plan_is_printed_part_by_part(invoke: Invoke) -> None:
    an_invoice(invoke)
    printed = invoke("invoice", "plan", "INV-1", "--parts", "2", "--first-on", FIRST)
    assert printed.exit_code == 0
    assert "INV-1 in 2 parts" in printed.stdout
    assert "PART" in printed.stdout
