"""The late-fee policy on a customer: agreed once, applied to every late bill."""

from __future__ import annotations

import json
from datetime import timedelta

from baywright.clock import FixedClock
from tests.conftest import Invoke, seed_open_order
from tests.desk_day import TODAY

YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
TERMS = 7
LATER = (TODAY + timedelta(days=TERMS * 2)).isoformat()


def a_late_invoice(invoke: Invoke) -> str:
    """Issue INV-1 on seven-day terms, so it is seven days late on LATER."""
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", str(TERMS))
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


def test_a_policy_is_recorded_and_read_back(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("partner", "late-fee", "CUS-1", "--rate", "1.50", "--grace", "5")
    assert printed.exit_code == 0
    assert "1.50% a month" in printed.stdout
    assert "after 5 days" in printed.stdout
    shown = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert shown["late_fee_rate"] == "1.50"
    assert shown["late_fee_grace_days"] == 5


def test_a_policy_can_be_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "late-fee", "CUS-1", "--rate", "1.50")
    cleared = invoke("partner", "late-fee", "CUS-1", "--clear")
    assert cleared.exit_code == 0
    assert "no late-fee policy" in cleared.stdout
    shown = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert shown["late_fee_rate"] is None
    assert shown["late_fee_grace_days"] is None


def test_a_bare_call_shows_the_policy(invoke: Invoke) -> None:
    seed_open_order(invoke)
    shown = invoke("partner", "late-fee", "CUS-1")
    assert shown.exit_code == 0
    assert "no late-fee policy" in shown.stdout


def test_a_rate_of_nothing_and_a_negative_grace_are_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    nothing = invoke("partner", "late-fee", "CUS-1", "--rate", "0.00")
    assert nothing.exit_code == 1
    assert "more than nothing" in nothing.stderr
    backwards = invoke("partner", "late-fee", "CUS-1", "--rate", "1.00", "--grace", "-1")
    assert backwards.exit_code == 1
    assert "cannot be negative" in backwards.stderr
    both = invoke("partner", "late-fee", "CUS-1", "--rate", "1.00", "--clear")
    assert both.exit_code == 2


def test_the_run_charges_each_customer_their_own_rate(invoke: Invoke) -> None:
    total = a_late_invoice(invoke)
    invoke("partner", "late-fee", "CUS-1", "--rate", "3.00", "--grace", "0")
    run = json.loads(invoke("--json", "invoice", "late-fees", "--policy", "--as-of", LATER).stdout)
    assert run["policy"] is True
    assert len(run["quotes"]) == 1
    assert float(run["quotes"][0]["fee"]) == round(float(total) * 0.03 * TERMS / 30, 2)


def test_a_customer_with_no_policy_is_left_alone(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    run = json.loads(invoke("--json", "invoice", "late-fees", "--policy", "--as-of", LATER).stdout)
    assert run["quotes"] == []
    printed = invoke("invoice", "late-fees", "--policy", "--as-of", LATER)
    assert "no bill is late enough" in printed.stdout


def test_a_rate_and_the_policies_together_are_refused(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    refused = invoke("invoice", "late-fees", "--rate", "1.50", "--policy", "--as-of", LATER)
    assert refused.exit_code == 1
    assert "not both" in refused.stderr


def test_a_run_with_neither_a_rate_nor_policies_is_refused(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    refused = invoke("invoice", "late-fees", "--as-of", LATER)
    assert refused.exit_code == 1
    assert "needs a rate" in refused.stderr


def test_the_policy_can_be_read_and_written_as_json(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = json.loads(
        invoke("--json", "partner", "late-fee", "CUS-1", "--rate", "2.00", "--grace", "3").stdout
    )
    assert written["late_fee_rate"] == "2.00"
    read = json.loads(invoke("--json", "partner", "late-fee", "CUS-1").stdout)
    assert read["late_fee_grace_days"] == 3


def test_the_policy_run_records_the_fee_it_quotes(invoke: Invoke, desk_clock: FixedClock) -> None:
    total = a_late_invoice(invoke)
    desk_clock.advance(days=2 * TERMS)
    invoke("partner", "late-fee", "CUS-1", "--rate", "3.00")
    run = json.loads(
        invoke("--json", "invoice", "late-fees", "--policy", "--record", "--as-of", LATER).stdout
    )
    assert run["charged"] == 1
    shown = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert float(shown["outstanding"]) == round(float(total) + float(run["total"]), 2)
    fees = json.loads(invoke("--json", "invoice", "fees", "INV-1").stdout)
    assert "3.00% a month" in str(fees["fees"][0]["reason"])


def test_the_policy_grace_and_a_dispute_both_keep_a_bill_out(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    invoke("partner", "late-fee", "CUS-1", "--rate", "3.00", "--grace", "30")
    inside = json.loads(
        invoke("--json", "invoice", "late-fees", "--policy", "--as-of", LATER).stdout
    )
    assert inside["quotes"] == []
    invoke("partner", "late-fee", "CUS-1", "--rate", "3.00", "--grace", "0")
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    disputed = json.loads(
        invoke("--json", "invoice", "late-fees", "--policy", "--as-of", LATER).stdout
    )
    assert disputed["quotes"] == []
