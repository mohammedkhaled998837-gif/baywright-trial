"""Late fees: what a stated monthly rate earns on a bill that is past its due date."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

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


def expected_fee(total: str, *, days: int, percent: str) -> str:
    """The fee the policy promises: the monthly rate, pro-rated by days, half up."""
    amount = Decimal(total) * Decimal(percent) / Decimal(100) * Decimal(days) / Decimal(30)
    return str(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def test_a_late_bill_earns_the_stated_rate_for_its_days(invoke: Invoke) -> None:
    total = a_late_invoice(invoke)
    run = json.loads(
        invoke("--json", "invoice", "late-fees", "--rate", "1.50", "--as-of", LATER).stdout
    )
    assert run["quotes"][0]["days_late"] == TERMS
    assert run["quotes"][0]["fee"] == expected_fee(total, days=TERMS, percent="1.50")
    assert run["total"] == run["quotes"][0]["fee"]
    assert run["charged"] == 0


def test_the_grace_period_keeps_a_bill_out_of_the_quote(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    run = json.loads(
        invoke(
            "--json", "invoice", "late-fees", "--rate", "1.50", "--grace", "10", "--as-of", LATER
        ).stdout
    )
    assert run["quotes"] == []
    printed = invoke("invoice", "late-fees", "--rate", "1.50", "--grace", "10", "--as-of", LATER)
    assert "no bill is late enough" in printed.stdout


def test_recording_the_fee_raises_what_the_bill_owes(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    total = a_late_invoice(invoke)
    desk_clock.advance(days=2 * TERMS)
    run = json.loads(
        invoke(
            "--json", "invoice", "late-fees", "--rate", "1.50", "--as-of", LATER, "--record"
        ).stdout
    )
    assert run["charged"] == 1
    shown = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert float(shown["outstanding"]) == round(float(total) + float(run["total"]), 2)
    fees = json.loads(invoke("--json", "invoice", "fees", "INV-1").stdout)
    assert "late fee" in str(fees["fees"][0]["reason"])


def test_a_disputed_bill_is_not_charged_for_being_late(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    run = json.loads(
        invoke("--json", "invoice", "late-fees", "--rate", "1.50", "--as-of", LATER).stdout
    )
    assert run["quotes"] == []


def test_a_rate_of_nothing_and_a_rate_above_the_cap_are_refused(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    nothing = invoke("invoice", "late-fees", "--rate", "0.00", "--as-of", LATER)
    assert nothing.exit_code == 1
    assert "more than nothing" in nothing.stderr
    greedy = invoke("invoice", "late-fees", "--rate", "101.00", "--as-of", LATER)
    assert greedy.exit_code == 1
    assert "not a rate anybody agreed" in greedy.stderr
    backwards = invoke("invoice", "late-fees", "--rate", "1.50", "--grace", "-1", "--as-of", LATER)
    assert backwards.exit_code == 1
    assert "cannot be negative" in backwards.stderr


def test_the_quote_is_printed_with_the_days_behind_it(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    printed = invoke("invoice", "late-fees", "--rate", "1.50", "--as-of", LATER)
    assert printed.exit_code == 0
    assert "quoted 1 late fees" in printed.stdout
    assert "DAYS LATE" in printed.stdout
    assert "INV-1" in printed.stdout
