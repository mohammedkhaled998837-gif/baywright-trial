"""The collections report: did the reminders collect the money, or just cost letters?"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def an_invoice(invoke: Invoke) -> str:
    """Issue INV-1 for one priced period and hand back its total."""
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


def test_a_bill_paid_after_two_reminders_counts_as_chased(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "remind", "INV-1", "--note", "first letter")
    invoke("invoice", "remind", "INV-1", "--note", "second letter")
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "collections").stdout)
    assert found["paid_in_full"] == 1
    assert found["reminded"] == 1
    assert found["paid_without_a_reminder"] == 0
    assert found["average_days_after_first"] == 0
    assert found["chased"][0]["reminders"] == 2
    assert found["chased"][0]["invoice"] == "INV-1"


def test_a_bill_paid_with_no_letter_is_counted_apart(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    printed = invoke("report", "collections")
    assert printed.exit_code == 0
    assert "0 of 1 paid bills were chased" in printed.stdout
    assert "nothing to average" in printed.stdout


def test_a_bill_closed_by_a_credit_was_never_paid(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", total, "--reason", "rate was wrong")
    found = json.loads(invoke("--json", "report", "collections").stdout)
    assert found["paid_in_full"] == 0
    assert found["reminded"] == 0


def test_money_that_arrived_with_no_letter_is_not_counted_as_collected(invoke: Invoke) -> None:
    """A bill paid on its own says nothing about what chasing achieves."""
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "collections").stdout)
    assert found["reminded"] == 0
    assert found["paid_without_a_reminder"] == 1


def test_one_customer_can_be_measured_alone(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "remind", "INV-1")
    invoke("invoice", "pay", "INV-1", "--amount", total)
    mine = json.loads(invoke("--json", "report", "collections", "--customer", "CUS-1").stdout)
    assert mine["reminded"] == 1
    other = json.loads(invoke("--json", "report", "collections", "--customer", "CUS-9").stdout)
    assert other["paid_in_full"] == 0
    assert other["chased"] == []


def test_an_open_bill_and_a_void_bill_are_not_counted(invoke: Invoke) -> None:
    an_invoice(invoke)
    found = json.loads(invoke("--json", "report", "collections").stdout)
    assert found["paid_in_full"] == 0
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    again = json.loads(invoke("--json", "report", "collections").stdout)
    assert again["paid_in_full"] == 0
    assert again["reminded"] == 0


def test_the_chase_is_printed_as_a_table(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "remind", "INV-1", "--note", "first letter")
    invoke("invoice", "pay", "INV-1", "--amount", total)
    printed = invoke("report", "collections")
    assert printed.exit_code == 0
    assert "1 of 1 paid bills were chased" in printed.stdout
    assert "INVOICE" in printed.stdout
    assert "DAYS TO PAY" in printed.stdout
    assert "INV-1" in printed.stdout


def test_the_chase_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "remind", "INV-1", "--note", "first letter")
    invoke("invoice", "pay", "INV-1", "--amount", total)
    target = tmp_path / "collections.csv"
    printed = invoke("report", "collections", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of chased bills" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "INVOICE,CUSTOMER,REMINDERS,DAYS TO PAY"
    assert lines[1] == "INV-1,CUS-1,1,0"


def test_the_chase_can_be_read_one_customer_at_a_time(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "remind", "INV-1", "--note", "first letter")
    invoke("invoice", "remind", "INV-1", "--note", "second letter")
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "collections", "--by-customer").stdout)
    assert found["count"] == 1
    assert found["customers"][0]["customer"] == "CUS-1"
    assert found["customers"][0]["chased"] == 1
    assert found["customers"][0]["reminders"] == 2
    target = tmp_path / "chase.csv"
    printed = invoke("report", "collections", "--by-customer", "--csv", str(target))
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,CHASED,REMINDERS,AVERAGE DAYS,WORST DAYS"
    assert lines[1] == "CUS-1,1,2,0,0"


def test_the_chase_can_be_bounded_to_bills_issued_since_a_day(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "remind", "INV-1", "--note", "first letter")
    invoke("invoice", "pay", "INV-1", "--amount", total)
    inside = json.loads(invoke("--json", "report", "collections", "--since", YESTERDAY).stdout)
    assert inside["reminded"] == 1
    outside = json.loads(invoke("--json", "report", "collections", "--since", TOMORROW).stdout)
    assert outside["reminded"] == 0
    assert outside["paid_in_full"] == 0
    per_customer = json.loads(
        invoke("--json", "report", "collections", "--by-customer", "--since", TOMORROW).stdout
    )
    assert per_customer["count"] == 0
